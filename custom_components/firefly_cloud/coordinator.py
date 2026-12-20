"""Data update coordinator for Firefly Cloud integration."""

import dataclasses
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import dates
from .api import FireflyAPIClient
from .const import DEFAULT_SCAN_INTERVAL, DEFAULT_TASK_LOOKAHEAD_DAYS, DOMAIN
from .exceptions import (
    FireflyAuthenticationError,
    FireflyConnectionError,
    FireflyDataError,
    FireflyRateLimitError,
    FireflyTokenExpiredError,
)
from .models import ChildData, FireflyData, Lesson, Task
from .subjects import class_subjects, with_subjects
from .task_changes import TaskChangeStore, apply_changes

_LOGGER = logging.getLogger(__name__)

# Repair issues the coordinator raises; each config entry gets its own copy (see issue_id)
ISSUE_KEYS = ("connection_error", "authentication_error", "rate_limit_error", "data_error", "unexpected_error")


def issue_id(key: str, entry_id: str | None) -> str:
    """Return the repair issue ID for an entry, so two entries' issues don't replace or clear each other."""
    return f"{key}_{entry_id}" if entry_id else key


@callback
def async_delete_entry_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Delete every repair issue raised for a config entry (on unload or removal)."""
    for key in ISSUE_KEYS:
        ir.async_delete_issue(hass, DOMAIN, issue_id(key, entry_id))


class FireflyUpdateCoordinator(DataUpdateCoordinator[FireflyData]):  # pylint: disable=too-many-instance-attributes
    """Class to manage fetching Firefly data."""

    # Declared so type checkers without Home Assistant's types know it (the rebuild assigns it directly)
    data: FireflyData

    def __init__(
        self,
        hass: HomeAssistant,
        api: FireflyAPIClient,
        task_lookahead_days: float = DEFAULT_TASK_LOOKAHEAD_DAYS,
        children_guids: Optional[List[str]] = None,
        change_store: Optional[TaskChangeStore] = None,
        *,
        config_entry: Optional[ConfigEntry] = None,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.api = api
        self.task_lookahead_days = task_lookahead_days
        self.children_guids = children_guids or []
        self._user_info: Optional[Dict[str, Any]] = None
        self._children_info: Optional[List[Dict[str, Any]]] = None
        self.change_store = change_store
        # Raw Firefly data from the last successful fetch, per child, so dashboard
        # changes can be re-applied without calling Firefly again
        self._last_raw: Dict[str, Dict[str, Any]] = {}

        # Failure tracking for issue registry
        self.consecutive_failures = 0
        self.consecutive_data_errors = 0

        # Statistics tracking
        self.statistics: Dict[str, Any] = {
            "total_updates": 0,
            "successful_updates": 0,
            "failed_updates": 0,
            "last_update_time": None,
            "last_success_time": None,
            "last_failure_time": None,
            "error_counts": {},  # Track errors by type
        }

    async def _async_update_data(self) -> FireflyData:
        """Fetch data from Firefly API.

        A child whose fetch fails is left out (its entities go unavailable) and the
        error is reported as usual, while the other children update. Only when every
        child fails does the update fail; an authentication error always fails it.
        """
        update_time = datetime.now(timezone.utc).isoformat()
        self.statistics["total_updates"] += 1
        self.statistics["last_update_time"] = update_time

        try:
            await self._ensure_user_and_children_info()

            # Calculate date ranges and fetch data
            now = dates.get_offset_time()
            date_ranges = self._calculate_date_ranges(now)
            # _ensure_user_and_children_info guarantees _user_info is not None
            assert self._user_info is not None
            target_guids = self.children_guids if self.children_guids else [self._user_info["guid"]]

            # Fetch data for all children
            children_data, failures = await self._fetch_all_children_data(target_guids, date_ranges, now)
        except Exception as err:
            raise self._handle_error(err) from err

        data = FireflyData(children=children_data, user_info=self._user_info, last_updated=now)
        self._log_update_statistics(children_data)

        if failures:
            # Some children updated: report the failure without failing the update or dismissing issues
            for guid, failure in failures.items():
                _LOGGER.warning("Could not update Firefly data for %s: %s", self._extract_child_name(guid), failure)
            self._handle_error(next(iter(failures.values())))
        else:
            # Update succeeded - reset counters and dismiss issues
            self._handle_update_success(update_time)

        return data

    def _handle_error(self, err: Exception) -> Exception:  # pylint: disable=too-many-return-statements
        """Count and log an update error, raise its repair issue if due, and return the exception to raise."""
        if isinstance(err, FireflyTokenExpiredError):
            self._track_failure("FireflyTokenExpiredError")
            _LOGGER.warning("Firefly authentication token expired, reauthentication required")
            # Token expired - immediate notification
            self._create_issue("authentication_error", "authentication_error", severity=ir.IssueSeverity.ERROR)
            return ConfigEntryAuthFailed("Authentication token expired")
        if isinstance(err, FireflyAuthenticationError):
            self._track_failure("FireflyAuthenticationError")
            _LOGGER.error("Firefly authentication error: %s", err)
            # Authentication error - immediate notification
            self._create_issue("authentication_error", "authentication_error", severity=ir.IssueSeverity.ERROR)
            return ConfigEntryAuthFailed(f"Authentication error: {err}")
        if isinstance(err, FireflyConnectionError):
            self._track_failure("FireflyConnectionError")
            self.consecutive_failures += 1
            _LOGGER.warning(
                "Connection error while updating Firefly data: %s (failure %d)", err, self.consecutive_failures
            )

            # Only notify after 3 consecutive failures
            if self.consecutive_failures >= 3:
                self._create_issue(
                    "connection_error",
                    "connection_error",
                    severity=ir.IssueSeverity.WARNING,
                    translation_placeholders={"consecutive_failures": str(self.consecutive_failures)},
                )
            return UpdateFailed(f"Connection error: {err}")
        if isinstance(err, FireflyRateLimitError):
            self._track_failure("FireflyRateLimitError")
            _LOGGER.warning("Rate limit error while updating Firefly data: %s", err)
            # Rate limit - immediate notification; the interval is fixed, so the issue says when it retries
            update_interval_minutes = int(DEFAULT_SCAN_INTERVAL.total_seconds() / 60)
            self._create_issue(
                "rate_limit_error",
                "rate_limit_error",
                severity=ir.IssueSeverity.WARNING,
                translation_placeholders={"update_interval": str(update_interval_minutes)},
            )
            return UpdateFailed("Rate limit exceeded")
        if isinstance(err, FireflyDataError):
            self._track_failure("FireflyDataError")
            self.consecutive_data_errors += 1
            _LOGGER.error("Data processing error: %s (error %d)", err, self.consecutive_data_errors)

            # Only notify after 2 consecutive data errors
            if self.consecutive_data_errors >= 2:
                self._create_issue(
                    "data_error",
                    "data_error",
                    severity=ir.IssueSeverity.WARNING,
                    translation_placeholders={"error_message": str(err)},
                )
            return UpdateFailed(f"Data processing error: {err}")

        self._track_failure("UnexpectedError")
        self.consecutive_failures += 1
        _LOGGER.error("Unexpected error updating Firefly data (failure %d)", self.consecutive_failures, exc_info=err)

        # Only notify after 2 consecutive unexpected errors
        if self.consecutive_failures >= 2:
            self._create_issue(
                "unexpected_error",
                "unexpected_error",
                severity=ir.IssueSeverity.ERROR,
                translation_placeholders={"error_message": str(err)},
            )
        return UpdateFailed(f"Unexpected error: {err}")

    async def _ensure_user_and_children_info(self) -> None:
        """Ensure user info and children info are fetched."""
        if not self._user_info:
            self._user_info = await self.api.get_user_info()

        if not self._children_info and self.children_guids:
            try:
                self._children_info = await self.api.get_children_info()
            except (FireflyConnectionError, FireflyAuthenticationError, FireflyTokenExpiredError) as err:
                _LOGGER.warning("Failed to fetch children info: %s", err)
                self._children_info = []

    def _calculate_date_ranges(self, now: datetime) -> Dict[str, datetime]:
        """Calculate date ranges for data fetching."""
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return {
            "today_start": today_start,
            "calendar_end": today_start + timedelta(days=30),
        }

    async def _fetch_all_children_data(
        self, target_guids: List[str], date_ranges: Dict[str, datetime], now: datetime
    ) -> tuple[Dict[str, ChildData], Dict[str, Exception]]:
        """Fetch data for all children, then build it; return the children built and each failed child's error.

        Every child is fetched before any is built, so an authentication error part
        way through leaves the stored dashboard changes and the last fetch exactly as
        they were. A child whose fetch fails (for any other reason) is left out, so
        one inaccessible child doesn't take the others down.

        Raises:
            FireflyAuthenticationError: any child's fetch was refused for authentication.
            Exception: every child's fetch failed (the first child's error).
        """
        raw_by_child: Dict[str, Dict[str, Any]] = {}
        failures: Dict[str, Exception] = {}
        for guid in target_guids:
            try:
                raw_by_child[guid] = await self._fetch_child_raw(guid, date_ranges)
            except FireflyAuthenticationError:
                raise
            except Exception as err:  # pylint: disable=broad-except
                failures[guid] = err
        if failures and not raw_by_child:
            # Every child failed: fail the whole update with the first error
            raise next(iter(failures.values()))
        children_data = {guid: self._build_child_data(guid, raw, now) for guid, raw in raw_by_child.items()}
        self._last_raw = raw_by_child
        return children_data, failures

    async def _fetch_child_raw(self, child_guid: str, date_ranges: Dict[str, datetime]) -> Dict[str, Any]:
        """Fetch a single child's raw Firefly data."""
        return {
            "events": await self.api.get_events(date_ranges["today_start"], date_ranges["calendar_end"], child_guid),
            "tasks": await self.api.get_tasks(student_guid=child_guid),
        }

    def _build_child_data(self, child_guid: str, raw: Dict[str, Any], now: datetime) -> ChildData:
        """Build a child's data from raw Firefly data, applying dashboard due date changes.

        The raw data is left unchanged, so it can be rebuilt from again.
        """
        by_class = class_subjects(raw["events"])
        if self.change_store is not None:
            # Remembered, so tasks keep their subjects through holidays when the timetable is empty
            by_class = self.change_store.remember_class_subjects(child_guid, by_class)
        tasks = [Task.from_firefly(task) for task in with_subjects(raw["tasks"], by_class)]
        return ChildData(
            guid=child_guid,
            name=self._extract_child_name(child_guid),
            tasks=tuple(apply_changes(self.change_store, child_guid, tasks, now)),
            lessons=self._build_lessons(raw["events"]),
            today=now.date(),
            lookahead_days=self.task_lookahead_days,
        )

    @staticmethod
    def _build_lessons(events: List[Dict[str, Any]]) -> tuple[Lesson, ...]:
        """Build lessons from Firefly events, skipping any without valid times, sorted by start."""
        lessons = []
        for event in events:
            try:
                lessons.append(Lesson.from_firefly(event))
            except (ValueError, KeyError, TypeError, AttributeError) as err:
                _LOGGER.warning("Error processing event data: %s", err)
        return tuple(sorted(lessons, key=lambda lesson: lesson.start))

    async def async_rebuild_from_last_fetch(self) -> None:
        """Re-apply dashboard changes to the last fetched data and push it out, without calling Firefly."""
        if not self.data or not self._last_raw:
            return
        now = dates.get_offset_time()
        children = {guid: self._build_child_data(guid, raw, now) for guid, raw in self._last_raw.items()}
        # Update the entities without async_set_updated_data, which would reschedule the next
        # Firefly poll (so every save would push it back) and, during an outage, mark the
        # stale data as a successful update
        self.data = dataclasses.replace(self.data, children=children)
        self.async_update_listeners()

    def _log_update_statistics(self, children: Dict[str, ChildData]) -> None:
        """Log statistics about the update."""
        _LOGGER.debug(
            "Successfully updated Firefly data for %d children: %d lessons, %d total tasks",
            len(children),
            sum(len(child.lessons) for child in children.values()),
            sum(len(child.tasks) for child in children.values()),
        )

    def _extract_child_name(self, child_guid: str) -> Optional[str]:
        """Extract child name from user info or children info."""
        # Check if this is the main user account
        if self._user_info and child_guid == self._user_info.get("guid"):
            return self._user_info.get("name") or self._user_info.get("fullname") or self._user_info.get("username")

        # For children, look up their names from children info
        if self._children_info:
            for child in self._children_info:
                if child.get("guid") == child_guid:
                    return child.get("name") or child.get("fullname")

        # If this is the user GUID, try username fallback
        if self._user_info and child_guid == self._user_info.get("guid"):
            return self._user_info.get("username")

        # Final fallback to GUID
        return child_guid

    @property
    def _entry_id(self) -> Optional[str]:
        return self.config_entry.entry_id if self.config_entry else None

    def _create_issue(
        self,
        key: str,
        translation_key: str,
        severity: ir.IssueSeverity = ir.IssueSeverity.ERROR,
        translation_placeholders: Optional[Dict[str, str]] = None,
    ) -> None:
        """Create or update this entry's copy of an issue in the issue registry."""
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id(key, self._entry_id),
            config_entry_id=self._entry_id,
            is_fixable=False,
            severity=severity,
            translation_key=translation_key,
            translation_placeholders=translation_placeholders or {},
        )

    def _dismiss_issue(self, key: str) -> None:
        """Dismiss this entry's copy of an issue from the issue registry."""
        ir.async_delete_issue(self.hass, DOMAIN, issue_id(key, self._entry_id))

    def _handle_update_success(self, update_time: str) -> None:
        """Handle successful update."""
        self.consecutive_failures = 0
        self.consecutive_data_errors = 0

        # Update statistics
        self.statistics["successful_updates"] += 1
        self.statistics["last_success_time"] = update_time

        # Dismiss any existing issues
        for key in ISSUE_KEYS:
            self._dismiss_issue(key)

    def _track_failure(self, error_type: str) -> None:
        """Track update failure statistics."""
        self.statistics["failed_updates"] += 1
        self.statistics["last_failure_time"] = datetime.now(timezone.utc).isoformat()

        # Track error counts by type
        if error_type not in self.statistics["error_counts"]:
            self.statistics["error_counts"][error_type] = 0
        self.statistics["error_counts"][error_type] += 1
