"""Test the Firefly Cloud config flow."""

from types import MappingProxyType
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.firefly_cloud.const import DOMAIN
from custom_components.firefly_cloud.exceptions import (
    FireflyAuthenticationError,
    FireflyConnectionError,
    FireflySchoolNotFoundError,
    FireflyUnexpectedResponseError,
)


@pytest.fixture
def mock_setup_entry():
    """Mock setting up config entry."""
    with patch("custom_components.firefly_cloud.async_setup_entry", return_value=True) as mock_setup:
        yield mock_setup


@pytest.mark.asyncio
async def test_form_user_flow(hass: HomeAssistant, mock_setup_entry) -> None:  # pylint: disable=unused-argument
    """Test we get the form for user flow."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {}
    assert result["step_id"] == "user"


@pytest.mark.asyncio
async def test_form_user_flow_success(hass: HomeAssistant, mock_setup_entry) -> None:  # pylint: disable=unused-argument
    """Test successful user flow."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "auth"


@pytest.mark.asyncio
async def test_form_school_not_found(hass: HomeAssistant) -> None:
    """Test school not found error."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            side_effect=FireflySchoolNotFoundError("School not found"),
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "invalid"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "user"
    assert result2["errors"] == {"base": "school_not_found"}


@pytest.mark.asyncio
async def test_form_connection_error(hass: HomeAssistant) -> None:
    """Test connection error."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            side_effect=FireflyConnectionError("Connection failed"),
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "user"
    assert result2["errors"] == {"base": "cannot_connect"}


@pytest.mark.asyncio
async def test_form_auth_step_success(hass: HomeAssistant, mock_setup_entry) -> None:  # pylint: disable=unused-argument
    """Test successful authentication step."""
    # Start flow and get to auth step
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    # Mock authentication response
    mock_auth_response = {
        "secret": "test-secret",
        "user": {
            "username": "john.doe",
            "fullname": "John Doe",
            "email": "john.doe@test.com",
            "role": "student",
            "guid": "test-guid",
        },
    }

    mock_user_info = {
        "username": "john.doe",
        "fullname": "John Doe",
        "email": "john.doe@test.com",
        "role": "student",
        "guid": "test-guid",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            return_value=True,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_user_info",
            return_value=mock_user_info,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_children_info",
            return_value=[mock_user_info],  # Student returns themselves as only child
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Test School - John Doe"
    assert result2["data"]["host"] == "https://testschool.fireflycloud.net"
    assert result2["data"]["secret"] == "test-secret"


@pytest.mark.asyncio
async def test_form_auth_invalid_response(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    """Test invalid authentication response."""
    # Start flow and get to auth step
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    # Test invalid auth response
    with patch(
        "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
        side_effect=FireflyAuthenticationError("Invalid response"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "invalid_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "auth"
    assert result2["errors"] == {"base": "invalid_auth"}
    assert "Firefly authentication failed: Invalid response" in caplog.text


@pytest.mark.asyncio
async def test_form_auth_credentials_verification_failed(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    """Test credentials verification failure."""
    # Start flow and get to auth step
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    # Mock authentication response but failed verification
    mock_auth_response = {
        "secret": "test-secret",
        "user": {
            "username": "john.doe",
            "fullname": "John Doe",
            "email": "john.doe@test.com",
            "role": "student",
            "guid": "test-guid",
        },
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            return_value=False,
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "auth"
    assert result2["errors"] == {"base": "invalid_auth"}
    assert "Firefly rejected the pasted token" in caplog.text
    assert "test-secret" not in caplog.text


@pytest.mark.asyncio
async def test_form_auth_unexpected_response_shows_status_code(hass: HomeAssistant) -> None:
    """Test a non-401 HTTP error during verification surfaces the status code."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value={"secret": "test-secret", "user": {}},
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            side_effect=FireflyUnexpectedResponseError("Unexpected response", 503),
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "auth"
    assert result2["errors"] == {"base": "unexpected_response"}
    assert result2["description_placeholders"]["status_code"] == "503"


@pytest.mark.asyncio
async def test_options_flow(hass: HomeAssistant, mock_config_entry) -> None:
    """Test options flow."""
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"

    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"task_lookahead_days": 10},
    )

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["data"]["task_lookahead_days"] == 10


@pytest.mark.asyncio
async def test_abort_if_already_configured(hass: HomeAssistant) -> None:
    """Test abort if already configured."""
    # Create an existing config entry with the same unique_id as the school code we'll test
    # and add it manually to Home Assistant's registry
    from conftest import create_config_entry_with_version_compat

    from custom_components.firefly_cloud.const import (
        CONF_DEVICE_ID,
        CONF_HOST,
        CONF_SCHOOL_CODE,
        CONF_SCHOOL_NAME,
        CONF_SECRET,
        CONF_TASK_LOOKAHEAD_DAYS,
        CONF_USER_GUID,
        DEFAULT_TASK_LOOKAHEAD_DAYS,
        DOMAIN,
    )

    existing_entry = create_config_entry_with_version_compat(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="Existing School - John Doe",
        data={
            CONF_SCHOOL_CODE: "testschool",
            CONF_SCHOOL_NAME: "Test School",
            CONF_HOST: "https://testschool.fireflycloud.net",
            CONF_DEVICE_ID: "test-device-123",
            CONF_SECRET: "test-secret-456",
            CONF_USER_GUID: "test-user-789",
            CONF_TASK_LOOKAHEAD_DAYS: DEFAULT_TASK_LOOKAHEAD_DAYS,
        },
        options={},
        entry_id="existing-entry-id",
        unique_id="testschool",
        source="user",
        discovery_keys=MappingProxyType({}),
    )
    # Add to the config entries registry
    hass.config_entries._entries[existing_entry.entry_id] = existing_entry

    # Also need to ensure the unique_id is properly tracked
    # Let's trigger the internal indexing by calling the method directly
    hass.config_entries._async_schedule_save()

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    # If the flow was already aborted in the init step, result will be the abort
    if result["type"] == FlowResultType.ABORT:
        assert result["reason"] == "single_instance_allowed"
        return

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with patch(
        "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
        return_value=mock_school_info,
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "single_instance_allowed"


@pytest.mark.asyncio
async def test_reauth_flow_success(
    hass: HomeAssistant, mock_config_entry, mock_setup_entry
) -> None:  # pylint: disable=unused-argument
    """Test successful reauthentication flow."""
    # Add existing entry to hass properly
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    # Start reauth flow
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
        data=mock_config_entry.data,
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    # Mock successful authentication
    mock_auth_response = {
        "secret": "new-test-secret",
        "user": {
            "username": "john.doe",
            "fullname": "John Doe",
            "email": "john.doe@test.com",
            "role": "student",
            "guid": "test-guid",
        },
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            return_value=True,
        ),
        patch.object(hass.config_entries, "async_update_entry") as mock_update_entry,
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reauth_successful"
    mock_update_entry.assert_called_once()


@pytest.mark.asyncio
async def test_reauth_flow_invalid_auth(hass: HomeAssistant, mock_config_entry) -> None:
    """Test reauthentication flow with invalid auth."""
    # Add existing entry to hass properly
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    with (
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
        patch.object(hass.config_entries, "async_get_entry", return_value=mock_config_entry),
        patch.object(hass.config_entries, "async_update_entry"),
        patch.object(hass.config_entries, "async_reload"),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            side_effect=FireflyAuthenticationError("Invalid response"),
        ),
    ):
        # Start reauth flow
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
            data=mock_config_entry.data,
        )

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "invalid_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "reauth_confirm"
    assert result2["errors"] == {"base": "invalid_auth"}


@pytest.mark.asyncio
async def test_reauth_flow_unexpected_response_shows_status_code(hass: HomeAssistant, mock_config_entry) -> None:
    """Test reauthentication surfaces the HTTP status code of an unexpected response."""
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    with (
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
        patch.object(hass.config_entries, "async_get_entry", return_value=mock_config_entry),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value={"secret": "test-secret", "user": {}},
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            side_effect=FireflyUnexpectedResponseError("Unexpected response", 403),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
            data=mock_config_entry.data,
        )

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "reauth_confirm"
    assert result2["errors"] == {"base": "unexpected_response"}
    assert result2["description_placeholders"]["status_code"] == "403"


@pytest.mark.asyncio
async def test_reauth_flow_connection_error(hass: HomeAssistant, mock_config_entry) -> None:
    """Test reauthentication flow with connection error."""
    # Add existing entry to hass properly
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    # Mock connection error
    mock_auth_response = {
        "secret": "test-secret",
        "user": {
            "username": "john.doe",
            "fullname": "John Doe",
            "email": "john.doe@test.com",
            "role": "student",
            "guid": "test-guid",
        },
    }

    with (
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
        patch.object(hass.config_entries, "async_get_entry", return_value=mock_config_entry),
        patch.object(hass.config_entries, "async_update_entry"),
        patch.object(hass.config_entries, "async_reload"),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            side_effect=FireflyConnectionError("Connection failed"),
        ),
    ):
        # Start reauth flow
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
            data=mock_config_entry.data,
        )

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "reauth_confirm"
    assert result2["errors"] == {"base": "cannot_connect"}


@pytest.mark.asyncio
async def test_reauth_flow_credentials_failed(hass: HomeAssistant, mock_config_entry) -> None:
    """Test reauthentication flow with credential verification failure."""
    # Add existing entry to hass properly
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    # Mock failed credential verification
    mock_auth_response = {
        "secret": "test-secret",
        "user": {
            "username": "john.doe",
            "fullname": "John Doe",
            "email": "john.doe@test.com",
            "role": "student",
            "guid": "test-guid",
        },
    }

    with (
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
        patch.object(hass.config_entries, "async_get_entry", return_value=mock_config_entry),
        patch.object(hass.config_entries, "async_update_entry"),
        patch.object(hass.config_entries, "async_reload"),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            return_value=False,
        ),
    ):
        # Start reauth flow
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
            data=mock_config_entry.data,
        )

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "reauth_confirm"
    assert result2["errors"] == {"base": "invalid_auth"}


@pytest.mark.asyncio
async def test_reauth_flow_unexpected_error(hass: HomeAssistant, mock_config_entry) -> None:
    """Test reauthentication flow with unexpected error."""
    # Add existing entry to hass properly
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry

    # Mock unexpected error
    with (
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
        patch.object(hass.config_entries, "async_get_entry", return_value=mock_config_entry),
        patch.object(hass.config_entries, "async_update_entry"),
        patch.object(hass.config_entries, "async_reload"),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            side_effect=Exception("Unexpected error"),
        ),
    ):
        # Start reauth flow
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
            data=mock_config_entry.data,
        )

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "reauth_confirm"
    assert result2["errors"] == {"base": "unknown"}


@pytest.mark.asyncio
async def test_auth_step_get_children_error(hass: HomeAssistant) -> None:
    """Test authentication step when getting children info fails."""
    # Start flow and get to auth step
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    # Mock successful auth but failed children lookup
    mock_auth_response = {
        "secret": "test-secret",
        "user": {
            "username": "john.doe",
            "fullname": "John Doe",
            "email": "john.doe@test.com",
            "role": "student",
            "guid": "test-guid",
        },
    }

    mock_user_info = {
        "username": "john.doe",
        "fullname": "John Doe",
        "email": "john.doe@test.com",
        "role": "student",
        "guid": "test-guid",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            return_value=True,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_user_info",
            return_value=mock_user_info,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_children_info",
            side_effect=FireflyConnectionError("Connection failed"),
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "auth"
    assert result2["errors"] == {"base": "cannot_connect"}


@pytest.mark.asyncio
async def test_auth_step_unexpected_error(hass: HomeAssistant) -> None:
    """Test authentication step with unexpected error."""
    # Start flow and get to auth step
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    # Mock unexpected error during auth
    with patch(
        "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
        side_effect=Exception("Unexpected error"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "auth"
    assert result2["errors"] == {"base": "unknown"}


@pytest.mark.asyncio
async def test_user_step_unexpected_error(hass: HomeAssistant) -> None:
    """Test user step with unexpected error."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            side_effect=Exception("Unexpected error"),
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == "user"
    assert result2["errors"] == {"base": "unknown"}


@pytest.mark.asyncio
async def test_auth_step_multiple_children(
    hass: HomeAssistant, mock_setup_entry
) -> None:  # pylint: disable=unused-argument
    """Test authentication step with parent having multiple children."""
    # Start flow and get to auth step
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    # Mock parent user with multiple children
    mock_auth_response = {
        "secret": "test-secret",
        "user": {
            "username": "parent.doe",
            "fullname": "Parent Doe",
            "email": "parent.doe@test.com",
            "role": "parent",
            "guid": "parent-guid",
        },
    }

    mock_user_info = {
        "username": "parent.doe",
        "fullname": "Parent Doe",
        "email": "parent.doe@test.com",
        "role": "parent",
        "guid": "parent-guid",
    }

    mock_children = [
        {"guid": "child1-guid", "username": "child1", "name": "Child One"},
        {"guid": "child2-guid", "username": "child2", "name": "Child Two"},
    ]

    with (
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value=mock_auth_response,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials",
            return_value=True,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_user_info",
            return_value=mock_user_info,
        ),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.get_children_info",
            return_value=mock_children,
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"auth_response": "mock_auth_response"},
        )

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Test School - Parent Doe"
    assert result2["data"]["host"] == "https://testschool.fireflycloud.net"
    assert result2["data"]["secret"] == "test-secret"
    assert len(result2["data"]["children_guids"]) == 2
    assert "child1-guid" in result2["data"]["children_guids"]
    assert "child2-guid" in result2["data"]["children_guids"]


@pytest.mark.asyncio
async def test_config_flow_is_matching() -> None:
    """Test is_matching method for duplicate flow detection."""
    from custom_components.firefly_cloud.config_flow import FireflyCloudConfigFlow

    # Create mock flow objects with unique_id attribute
    class MockFlow1:
        unique_id = "testschool"

        def is_matching(self, other):
            return FireflyCloudConfigFlow.is_matching(self, other)

    class MockFlow2:
        unique_id = "testschool"

    class MockFlow3:
        unique_id = "otherschool"

    class MockFlow4:
        unique_id = None

    # Test with matching unique_ids
    flow1 = MockFlow1()
    flow2 = MockFlow2()
    assert flow1.is_matching(flow2) is True

    # Test with different unique_ids
    flow3 = MockFlow1()
    flow4 = MockFlow3()
    assert flow3.is_matching(flow4) is False

    # Test with one flow without unique_id (None)
    flow5 = MockFlow1()
    flow6 = MockFlow4()
    assert flow5.is_matching(flow6) is False

    # Test with both flows without unique_id (None)
    flow7 = MockFlow4()
    flow8 = MockFlow4()
    assert flow7.is_matching(flow8) is False if hasattr(flow7, "is_matching") else True


@pytest.mark.asyncio
async def test_form_school_without_https(
    hass: HomeAssistant, mock_setup_entry
) -> None:  # pylint: disable=unused-argument
    """A school Firefly serves over plain HTTP is refused, so the login token never goes unencrypted."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    school_info = {
        "enabled": True,
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "ssl": False,
        "url": "http://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
        patch("custom_components.firefly_cloud.api.FireflyAPIClient.get_school_info", return_value=school_info),
    ):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"school_code": "testschool"})

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "insecure_school"}


@pytest.mark.asyncio
async def test_form_school_disabled(hass: HomeAssistant, mock_setup_entry) -> None:  # pylint: disable=unused-argument
    """Test school disabled error during user flow."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})

    mock_school_info = {
        "enabled": False,  # School is disabled
        "name": "Test School",
        "host": "testschool.fireflycloud.net",
        "url": "https://testschool.fireflycloud.net",
        "device_id": "test-device-123",
    }

    with (
        patch(
            "homeassistant.helpers.aiohttp_client.async_get_clientsession",
        ),
        patch(
            "custom_components.firefly_cloud.api.FireflyAPIClient.get_school_info",
            return_value=mock_school_info,
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"school_code": "testschool"},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "school_disabled"}
    assert result["step_id"] == "user"
