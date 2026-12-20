"""Repair issues belong to one config entry, so entries don't replace or clear each other's."""

from types import MappingProxyType
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.firefly_cloud import async_remove_entry, async_unload_entry
from custom_components.firefly_cloud.const import DOMAIN
from custom_components.firefly_cloud.coordinator import FireflyUpdateCoordinator, issue_id
from custom_components.firefly_cloud.exceptions import FireflyRateLimitError
from tests.conftest import create_config_entry_with_version_compat


@pytest_asyncio.fixture
async def issues(hass: HomeAssistant) -> ir.IssueRegistry:
    """A real issue registry (the hass fixture has a mock one)."""
    hass.data.pop("issue_registry", None)
    with patch("homeassistant.helpers.storage.Store.async_load", return_value=None):
        await ir.async_load(hass)
    return ir.async_get(hass)


def _coordinator(hass: HomeAssistant, api, entry_id: str) -> FireflyUpdateCoordinator:
    """A coordinator for a config entry Home Assistant knows (issues can only link to known entries)."""
    entry = create_config_entry_with_version_compat(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title=entry_id,
        data={},
        options={},
        entry_id=entry_id,
        unique_id=entry_id,
        source="user",
        discovery_keys=MappingProxyType({}),
    )
    hass.config_entries._entries[entry_id] = entry  # pylint: disable=protected-access
    return FireflyUpdateCoordinator(hass=hass, api=api, config_entry=entry)


def _api(mock_api, *, rate_limited: bool) -> AsyncMock:
    api = AsyncMock()
    api.get_user_info = mock_api.get_user_info
    api.get_children_info = mock_api.get_children_info
    api.get_events = mock_api.get_events
    api.get_tasks = AsyncMock(side_effect=FireflyRateLimitError("slow down")) if rate_limited else mock_api.get_tasks
    return api


@pytest.mark.asyncio
async def test_one_entry_recovering_keeps_the_other_entrys_issue(hass: HomeAssistant, mock_api, issues) -> None:
    """A healthy update of one entry doesn't clear another entry's issue (they used to share an ID and flap)."""
    failing = _coordinator(hass, _api(mock_api, rate_limited=True), "entry-a")
    healthy = _coordinator(hass, _api(mock_api, rate_limited=False), "entry-b")

    with pytest.raises(UpdateFailed):
        await failing._async_update_data()
    await healthy._async_update_data()

    issue = issues.async_get_issue(DOMAIN, issue_id("rate_limit_error", "entry-a"))
    assert issue is not None
    assert issue.translation_key == "rate_limit_error"
    assert issue.config_entry_id == "entry-a"
    assert issues.async_get_issue(DOMAIN, issue_id("rate_limit_error", "entry-b")) is None


@pytest.mark.asyncio
async def test_successful_update_clears_its_own_issue(hass: HomeAssistant, mock_api, issues) -> None:
    """An entry's own successful update clears its issue."""
    api = _api(mock_api, rate_limited=True)
    coordinator = _coordinator(hass, api, "entry-a")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    api.get_tasks = mock_api.get_tasks

    await coordinator._async_update_data()

    assert issues.async_get_issue(DOMAIN, issue_id("rate_limit_error", "entry-a")) is None


@pytest.mark.asyncio
async def test_unload_and_remove_delete_the_entrys_issues(
    hass: HomeAssistant, mock_config_entry: ConfigEntry, issues
) -> None:
    """Unloading or removing an entry deletes its issues and leaves other entries' alone."""

    def create(key: str, entry_id: str) -> None:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id(key, entry_id),
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
        )

    create("connection_error", mock_config_entry.entry_id)
    create("data_error", mock_config_entry.entry_id)
    create("connection_error", "other-entry")
    hass.data.setdefault(DOMAIN, {})[mock_config_entry.entry_id] = AsyncMock(change_store=None)

    with patch.object(hass.config_entries, "async_unload_platforms", return_value=True):
        assert await async_unload_entry(hass, mock_config_entry)

    assert issues.async_get_issue(DOMAIN, issue_id("connection_error", mock_config_entry.entry_id)) is None
    assert issues.async_get_issue(DOMAIN, issue_id("data_error", mock_config_entry.entry_id)) is None
    assert issues.async_get_issue(DOMAIN, issue_id("connection_error", "other-entry")) is not None

    create("authentication_error", mock_config_entry.entry_id)
    with patch("custom_components.firefly_cloud.TaskChangeStore") as store_class:
        store_class.return_value.async_remove = AsyncMock()
        await async_remove_entry(hass, mock_config_entry)

    assert issues.async_get_issue(DOMAIN, issue_id("authentication_error", mock_config_entry.entry_id)) is None
    assert issues.async_get_issue(DOMAIN, issue_id("connection_error", "other-entry")) is not None


def test_issue_id_without_an_entry_is_the_key() -> None:
    """A coordinator made without a config entry (e.g. in tests) keeps the plain key."""
    assert issue_id("data_error", None) == "data_error"
    assert issue_id("data_error", "abc") == "data_error_abc"
