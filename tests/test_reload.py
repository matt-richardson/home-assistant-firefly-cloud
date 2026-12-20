"""Reauth and options changes reload the entry exactly once, through Home Assistant's own scheduling."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import frame

from custom_components import firefly_cloud
from custom_components.firefly_cloud import config_flow
from custom_components.firefly_cloud.const import CONF_SECRET, CONF_TASK_LOOKAHEAD_DAYS, DOMAIN


@pytest.fixture
def setups(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch):
    """Run the real async_setup_entry with Firefly mocked; yield the API client class mock (one call per setup)."""
    api = AsyncMock()
    api.verify_credentials.return_value = True
    coordinator = MagicMock()
    coordinator.async_config_entry_first_refresh = AsyncMock()
    coordinator.async_shutdown = AsyncMock()
    coordinator.change_store = None
    integration = MagicMock(domain=DOMAIN, is_built_in=False)
    integration.async_get_component = AsyncMock(return_value=firefly_cloud)
    integration.async_get_platform = AsyncMock(return_value=config_flow)
    # Home Assistant's usage reports (e.g. a reload alongside an update listener) need the frame helper
    # (set through monkeypatch, so other tests still run without it)
    monkeypatch.setattr(frame._hass, "hass", hass)  # pylint: disable=protected-access
    # The component is already set up, so Home Assistant sets up and reloads the entry directly
    hass.config.components.add(DOMAIN)
    with (
        patch("homeassistant.loader.async_get_integration", return_value=integration),
        # Usage reports name the integration as a custom one, so they're logged rather than raised
        patch("homeassistant.helpers.frame.async_get_issue_integration", return_value=integration),
        patch("custom_components.firefly_cloud.FireflyAPIClient", return_value=api) as api_class,
        patch("custom_components.firefly_cloud.FireflyUpdateCoordinator", return_value=coordinator),
        patch("custom_components.firefly_cloud.TaskChangeStore") as store_class,
        patch("custom_components.firefly_cloud.async_register_frontend", new=AsyncMock()),
        patch("homeassistant.helpers.aiohttp_client.async_get_clientsession"),
    ):
        store_class.return_value.async_load = AsyncMock()
        yield api_class


@pytest.mark.asyncio
async def test_reauth_reloads_once_without_usage_warning(
    hass: HomeAssistant, mock_config_entry, setups, caplog: pytest.LogCaptureFixture
) -> None:
    """A successful reauth saves the new secret and reloads the entry once, with no update listener warning."""
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry
    with (
        patch.object(hass.config_entries, "async_forward_entry_setups", new=AsyncMock(return_value=True)),
        patch.object(hass.config_entries, "async_unload_platforms", new=AsyncMock(return_value=True)),
        patch(
            "custom_components.firefly_cloud.config_flow.FireflyAPIClient.parse_authentication_response",
            return_value={"secret": "new-secret"},
        ),
        patch("custom_components.firefly_cloud.config_flow.FireflyAPIClient.verify_credentials", return_value=True),
    ):
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
        assert mock_config_entry.state is ConfigEntryState.LOADED
        assert setups.call_count == 1
        assert not mock_config_entry.update_listeners

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": mock_config_entry.entry_id},
            data=mock_config_entry.data,
        )
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"auth_response": "<token/>"})
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_SECRET] == "new-secret"
    assert setups.call_count == 2  # the first setup and exactly one reload
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert "update listener" not in caplog.text


@pytest.mark.asyncio
async def test_options_change_reloads_once(hass: HomeAssistant, mock_config_entry, setups) -> None:
    """Changing options reloads the entry once."""
    hass.config_entries._entries[mock_config_entry.entry_id] = mock_config_entry
    with (
        patch.object(hass.config_entries, "async_forward_entry_setups", new=AsyncMock(return_value=True)),
        patch.object(hass.config_entries, "async_unload_platforms", new=AsyncMock(return_value=True)),
    ):
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], user_input={CONF_TASK_LOOKAHEAD_DAYS: 10}
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options[CONF_TASK_LOOKAHEAD_DAYS] == 10
    assert setups.call_count == 2
    assert mock_config_entry.state is ConfigEntryState.LOADED
