"""Config flow for Firefly Cloud integration."""

import logging
from typing import Any, Dict, Optional

import probatio
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import aiohttp_client, selector

from .api import FireflyAPIClient
from .const import (
    CONF_CHILDREN_GUIDS,
    CONF_DEVICE_ID,
    CONF_HOST,
    CONF_SCHOOL_CODE,
    CONF_SCHOOL_NAME,
    CONF_SECRET,
    CONF_SHOW_CLASS_TIMES,
    CONF_TASK_LOOKAHEAD_DAYS,
    CONF_USER_GUID,
    DEFAULT_SHOW_CLASS_TIMES,
    DEFAULT_TASK_LOOKAHEAD_DAYS,
    DOMAIN,
)
from .entry_config import entry_option
from .exceptions import (
    FireflyAuthenticationError,
    FireflyConnectionError,
    FireflySchoolNotFoundError,
    FireflyUnexpectedResponseError,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_SCHOOL_CODE): str,
    }
)

STEP_AUTH_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required("auth_response"): str,
    }
)


class FireflyCloudConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Handle a config flow for Firefly Cloud."""

    VERSION = 1

    def is_matching(self, other_flow: config_entries.ConfigFlow) -> bool:
        """Return True if other_flow is matching this flow."""
        # Check if the flows have the same unique ID (school code)
        if hasattr(self, "unique_id") and hasattr(other_flow, "unique_id"):
            return self.unique_id == other_flow.unique_id and self.unique_id is not None
        return False

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._school_info: Optional[Dict[str, Any]] = None
        self._api_client: Optional[FireflyAPIClient] = None
        self._error_status_code = ""

    async def async_step_user(self, user_input: Optional[Dict[str, Any]] = None):  # type: ignore[override]
        """Handle the initial step."""
        errors: Dict[str, str] = {}

        if user_input is not None:
            try:
                # Get school information
                session = aiohttp_client.async_get_clientsession(self.hass)
                self._school_info = await FireflyAPIClient.get_school_info(session, user_input[CONF_SCHOOL_CODE])

                if not self._school_info["enabled"]:
                    errors["base"] = "school_disabled"
                elif not str(self._school_info["url"]).startswith("https://"):
                    # The login token is sent with every request, so never over plain HTTP
                    _LOGGER.warning("Firefly reports %s without HTTPS; refusing to connect", self._school_info["url"])
                    errors["base"] = "insecure_school"
                else:
                    # Check for existing entries with the same school
                    await self.async_set_unique_id(user_input[CONF_SCHOOL_CODE])
                    self._abort_if_unique_id_configured()

                    # Create API client for authentication
                    self._api_client = FireflyAPIClient(
                        session=session,
                        host=self._school_info["url"],
                        device_id=self._school_info["device_id"],
                        secret="",  # Will be set after authentication
                    )

            except FireflySchoolNotFoundError:
                errors["base"] = "school_not_found"
            except FireflyConnectionError:
                errors["base"] = "cannot_connect"
            except Exception as exc:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected error during school lookup: %s", exc)
                errors["base"] = "unknown"
            else:
                # Only proceed to auth step if no errors occurred during school lookup
                if not errors:
                    return await self.async_step_auth()

        return self.async_show_form(  # type: ignore[return-value]
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "school_code_help": "Enter your school's Firefly code (usually found in your school's Firefly URL)"
            },
        )

    async def async_step_auth(self, user_input: Optional[Dict[str, Any]] = None) -> FlowResult:
        """Handle the authentication step."""
        errors: Dict[str, str] = {}

        if user_input is not None:
            if not self._api_client or not self._school_info:
                errors["base"] = "unknown"
            else:
                try:
                    # Parse authentication response
                    auth_data = await self._api_client.parse_authentication_response(user_input["auth_response"])

                    # Update API client with secret
                    self._api_client._secret = auth_data["secret"]

                    # Verify credentials work
                    if not await self._api_client.verify_credentials():
                        _LOGGER.warning("Firefly rejected the pasted token (credential verification failed)")
                        errors["base"] = "invalid_auth"
                    else:
                        # Get user info to validate
                        user_info = await self._api_client.get_user_info()

                        # Get children info for parent accounts
                        children_info = await self._api_client.get_children_info()
                        children_guids = [child["guid"] for child in children_info]

                        # Create title based on role
                        title = f"{self._school_info['name']} - {user_info['fullname']}"

                        # Create the config entry
                        return self.async_create_entry(  # type: ignore[return-value]
                            title=title,
                            data={
                                CONF_SCHOOL_CODE: self.unique_id,
                                CONF_SCHOOL_NAME: self._school_info["name"],
                                CONF_HOST: self._school_info["url"],
                                CONF_DEVICE_ID: self._school_info["device_id"],
                                CONF_SECRET: auth_data["secret"],
                                CONF_USER_GUID: user_info["guid"],
                                CONF_CHILDREN_GUIDS: children_guids,
                                CONF_TASK_LOOKAHEAD_DAYS: DEFAULT_TASK_LOOKAHEAD_DAYS,
                            },
                        )

                except FireflyAuthenticationError as exc:
                    _LOGGER.warning("Firefly authentication failed: %s", exc)
                    errors["base"] = "invalid_auth"
                except FireflyConnectionError as exc:
                    _LOGGER.warning("Could not connect to Firefly during authentication: %s", exc)
                    errors["base"] = "cannot_connect"
                except FireflyUnexpectedResponseError as exc:
                    _LOGGER.warning("Firefly returned HTTP %s during authentication: %s", exc.status_code, exc)
                    errors["base"] = "unexpected_response"
                    self._error_status_code = str(exc.status_code)
                except Exception:  # pylint: disable=broad-except
                    _LOGGER.exception("Unexpected error during authentication")
                    errors["base"] = "unknown"

        # Show authentication form with browser redirect URL
        if not self._api_client or not self._school_info:
            return self.async_abort(reason="missing_configuration")  # type: ignore[return-value]
        auth_url = self._api_client.get_auth_url()

        return self.async_show_form(  # type: ignore[return-value]
            step_id="auth",
            data_schema=STEP_AUTH_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "auth_url": auth_url,
                "device_id": self._school_info["device_id"],
                "status_code": self._error_status_code,
            },
            last_step=False,
        )

    async def async_step_reauth(self, entry_data: Dict[str, Any]) -> FlowResult:
        """Handle reauthentication."""
        # Store the entry for later use
        entry_id = entry_data.get("entry_id")
        if entry_id:
            self.context["entry_id"] = entry_id

        # Recreate school info from stored data
        self._school_info = {
            "name": entry_data.get(CONF_SCHOOL_NAME),
            "url": entry_data.get(CONF_HOST),
            "device_id": entry_data.get(CONF_DEVICE_ID),
        }

        # Create API client for reauthentication
        session = aiohttp_client.async_get_clientsession(self.hass)
        self._api_client = FireflyAPIClient(
            session=session,
            host=self._school_info["url"],
            device_id=self._school_info["device_id"],
            secret="",  # Will be set after authentication
        )

        return await self.async_step_reauth_confirm()

    async def _handle_reauth_input(self, user_input: Dict[str, Any]) -> Dict[str, str]:
        """Handle reauthentication input processing.

        Returns a dict of errors (empty dict if successful).
        """
        assert self._api_client is not None  # Caller ensures this is not None
        errors: Dict[str, str] = {}
        try:
            # Parse authentication response
            auth_data = await self._api_client.parse_authentication_response(user_input["auth_response"])

            # Update API client with secret
            self._api_client._secret = auth_data["secret"]

            # Verify credentials work
            if not await self._api_client.verify_credentials():
                _LOGGER.warning("Firefly rejected the pasted token during reauthentication")
                errors["base"] = "invalid_auth"
                return errors

            # Update the existing config entry
            entry_id = self.context.get("entry_id")
            if not entry_id:
                errors["base"] = "invalid_auth"
                return errors

            entry = self.hass.config_entries.async_get_entry(entry_id)
            if not entry:
                errors["base"] = "invalid_auth"
                return errors

            new_data = entry.data.copy()
            new_data[CONF_SECRET] = auth_data["secret"]

            self.hass.config_entries.async_update_entry(entry, data=new_data)

            # Reload the integration
            await self.hass.config_entries.async_reload(entry_id)

        except FireflyAuthenticationError as exc:
            _LOGGER.warning("Firefly reauthentication failed: %s", exc)
            errors["base"] = "invalid_auth"
        except FireflyConnectionError as exc:
            _LOGGER.warning("Could not connect to Firefly during reauthentication: %s", exc)
            errors["base"] = "cannot_connect"
        except FireflyUnexpectedResponseError as exc:
            _LOGGER.warning("Firefly returned HTTP %s during reauthentication: %s", exc.status_code, exc)
            errors["base"] = "unexpected_response"
            self._error_status_code = str(exc.status_code)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception("Unexpected error during reauthentication")
            errors["base"] = "unknown"

        return errors

    async def async_step_reauth_confirm(self, user_input: Optional[Dict[str, Any]] = None) -> FlowResult:
        """Handle reauthentication confirmation."""
        errors: Dict[str, str] = {}

        if user_input is not None:
            if not self._api_client:
                errors["base"] = "unknown"
            else:
                errors = await self._handle_reauth_input(user_input)
                if not errors:
                    return self.async_abort(reason="reauth_successful")  # type: ignore[return-value]

        # Show reauthentication form
        if not self._api_client or not self._school_info:
            return self.async_abort(reason="missing_configuration")  # type: ignore[return-value]
        auth_url = self._api_client.get_auth_url()

        return self.async_show_form(  # type: ignore[return-value]
            step_id="reauth_confirm",
            data_schema=STEP_AUTH_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "auth_url": auth_url,
                "device_id": self._school_info["device_id"],
                "status_code": self._error_status_code,
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> "FireflyCloudOptionsFlowHandler":
        """Get the options flow for this handler."""
        return FireflyCloudOptionsFlowHandler(config_entry)


class FireflyCloudOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle Firefly Cloud options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        # Store config entry using the private attribute that HA's compatibility layer expects
        # This works with both old HA versions (which need it) and new versions (which look for it)
        super().__init__()
        self._config_entry = config_entry  # type: ignore[misc]

    # Only define config_entry property if the parent class doesn't have it (older HA versions)
    # The conditional definition is needed for compatibility across HA versions
    if not hasattr(config_entries.OptionsFlow, "config_entry"):

        @property  # type: ignore[misc]
        def config_entry(self) -> config_entries.ConfigEntry:
            """Return the config entry for older HA versions that don't provide it."""
            return self._config_entry

    async def async_step_init(self, user_input: Optional[Dict[str, Any]] = None) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)  # type: ignore[return-value]

        options_schema = probatio.Schema(
            {
                probatio.Optional(
                    CONF_TASK_LOOKAHEAD_DAYS,
                    default=entry_option(self.config_entry, CONF_TASK_LOOKAHEAD_DAYS, DEFAULT_TASK_LOOKAHEAD_DAYS),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1,
                        max=30,
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                probatio.Optional(
                    CONF_SHOW_CLASS_TIMES,
                    default=entry_option(self.config_entry, CONF_SHOW_CLASS_TIMES, DEFAULT_SHOW_CLASS_TIMES),
                ): bool,
            }
        )

        return self.async_show_form(  # type: ignore[return-value]
            step_id="init",
            data_schema=options_schema,
            description_placeholders={
                "task_lookahead_help": "Number of days ahead to look for upcoming tasks (1-30 days)",
                "show_class_times_help": "Show class start/end times as prefix (e.g., '8.45-9.45: English')",
            },
        )
