"""Tests for applying dashboard due date changes in the coordinator."""

import copy
from datetime import datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.firefly_cloud.coordinator import FireflyUpdateCoordinator
from custom_components.firefly_cloud.exceptions import FireflyConnectionError
from tests.conftest import firefly_due


@pytest.fixture
def change_store():
    """A TaskChangeStore whose persistence is mocked."""
    from unittest.mock import MagicMock, patch

    from custom_components.firefly_cloud.task_changes import TaskChangeStore

    with patch("custom_components.firefly_cloud.task_changes.Store"):
        store = TaskChangeStore(MagicMock(), "entry-1")
    return store


def _dated_task(task_id, days_from_today, title=None):
    return {
        "id": task_id,
        "title": title or f"task {task_id}",
        "dueDate": firefly_due(days_from_today),
        "completionStatus": "Todo",
    }


def _child(data):
    return next(iter(data.children.values()))


def _titles(tasks):
    return [t.title for t in tasks]


async def _coordinator_with(hass, mock_api, change_store, tasks):
    mock_api.get_tasks.return_value = tasks
    coordinator = FireflyUpdateCoordinator(hass=hass, api=mock_api, task_lookahead_days=7, change_store=change_store)
    coordinator.data = await coordinator._async_update_data()
    return coordinator


def _today():
    from custom_components.firefly_cloud.dates import get_offset_time

    return get_offset_time().date()


@pytest.mark.asyncio
async def test_change_moves_task_out_of_overdue(hass: HomeAssistant, mock_api, change_store):
    """A dashboard date change counts straight away in the filters."""
    from custom_components.firefly_cloud.task_changes import set_change

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, -1, "Late")])
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today() - timedelta(days=1),
        new_due=_today() + timedelta(days=3),
        reason="x",
        now=datetime.now(),
    )

    child = _child(await coordinator._async_update_data())

    assert _titles(child.overdue(_today())) == []
    assert _titles(child.upcoming(_today())) == ["Late"]
    [task] = child.upcoming(_today())
    assert task.due_date_changed is True
    assert task.change_reason == "x"
    assert task.firefly_due == _today() - timedelta(days=1)
    assert task.due == _today() + timedelta(days=3)
    assert task.change["active"]["new_due_date"] == (_today() + timedelta(days=3)).isoformat()


@pytest.mark.asyncio
async def test_unchanged_task_fields(hass: HomeAssistant, mock_api, change_store):
    """Tasks without a change report Firefly's date and no change."""
    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, 2)])
    [task] = _child(coordinator.data).tasks
    assert task.due_date_changed is False
    assert task.change_reason is None
    assert task.firefly_due == _today() + timedelta(days=2)
    assert task.change["active"] is None


@pytest.mark.asyncio
async def test_note_only_stays_overdue(hass: HomeAssistant, mock_api, change_store):
    """A note doesn't change the date, so the task stays overdue."""
    from custom_components.firefly_cloud.task_changes import set_change

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, -1, "Late")])
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today() - timedelta(days=1),
        new_due=None,
        reason="Doing it in class today",
        now=datetime.now(),
    )

    overdue = _child(await coordinator._async_update_data()).overdue(_today())

    assert _titles(overdue) == ["Late"]
    assert overdue[0].due_date_changed is False
    assert overdue[0].change_reason == "Doing it in class today"


@pytest.mark.asyncio
async def test_school_change_wins(hass: HomeAssistant, mock_api, change_store):
    """When Firefly's date changes, it replaces the dashboard date."""
    from custom_components.firefly_cloud.task_changes import set_change

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, 0)])
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today(),
        new_due=_today() + timedelta(days=5),
        reason=None,
        now=datetime.now(),
    )

    mock_api.get_tasks.return_value = [_dated_task(1, 2)]
    [task] = _child(await coordinator._async_update_data()).tasks

    assert task.due == _today() + timedelta(days=2)
    assert task.due_date_changed is False
    assert task.change["ended"][-1]["ended_by"] == "school_changed"


@pytest.mark.asyncio
async def test_observing_saves_store(hass: HomeAssistant, mock_api, change_store):
    """New or changed Firefly dates are saved; an unchanged poll doesn't save again."""
    from unittest.mock import MagicMock

    change_store.async_save_delayed = MagicMock()
    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, 2)])
    saves = change_store.async_save_delayed.call_count
    assert saves >= 1
    await coordinator._async_update_data()
    assert change_store.async_save_delayed.call_count == saves


@pytest.mark.asyncio
async def test_rebuild_does_not_call_api(hass: HomeAssistant, mock_api, change_store):
    """Rebuilding after a change reuses the last fetch and pushes the new data."""
    from unittest.mock import MagicMock

    from custom_components.firefly_cloud.task_changes import set_change

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, -1, "Late")])
    coordinator.async_set_updated_data = MagicMock()
    coordinator.async_update_listeners = MagicMock()
    change_store.async_save_delayed = MagicMock()
    calls = (mock_api.get_tasks.call_count, mock_api.get_events.call_count)
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today() - timedelta(days=1),
        new_due=_today(),
        reason=None,
        now=datetime.now(),
    )

    await coordinator.async_rebuild_from_last_fetch()

    assert (mock_api.get_tasks.call_count, mock_api.get_events.call_count) == calls
    # Entities are updated without rescheduling the next Firefly poll
    coordinator.async_set_updated_data.assert_not_called()
    coordinator.async_update_listeners.assert_called_once()
    assert coordinator.last_update_success is True
    new_data = coordinator.data
    assert _titles(_child(new_data).due_today(_today())) == ["Late"]
    assert _child(new_data).lessons == _child(coordinator.data).lessons
    # The service saves the change itself; with no new Firefly dates the rebuild has nothing to save
    change_store.async_save_delayed.assert_not_called()


@pytest.mark.asyncio
async def test_rebuild_without_data_does_nothing(hass: HomeAssistant, mock_api, change_store):
    """Before the first successful update there's nothing to rebuild."""
    from unittest.mock import MagicMock

    coordinator = FireflyUpdateCoordinator(hass=hass, api=mock_api, change_store=change_store)
    coordinator.async_set_updated_data = MagicMock()
    await coordinator.async_rebuild_from_last_fetch()
    coordinator.async_set_updated_data.assert_not_called()


@pytest.mark.asyncio
async def test_failed_update_keeps_changes(hass: HomeAssistant, mock_api, change_store):
    """A failed fetch never clears saved changes."""
    from custom_components.firefly_cloud.task_changes import set_change, task_record

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, -1)])
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today() - timedelta(days=1),
        new_due=_today(),
        reason=None,
        now=datetime.now(),
    )

    mock_api.get_tasks.side_effect = FireflyConnectionError("down")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()

    assert task_record(change_store.state, child_guid, 1)["active"] is not None


@pytest.mark.asyncio
async def test_one_child_failing_updates_the_others_and_leaves_its_changes(hass: HomeAssistant, mock_api, change_store):
    """A child whose fetch fails is left out with its changes untouched; the other children still update."""
    from custom_components.firefly_cloud.task_changes import set_change, task_record

    mock_api.get_tasks.side_effect = None
    mock_api.get_tasks.return_value = [_dated_task(1, 0)]
    coordinator = FireflyUpdateCoordinator(
        hass=hass, api=mock_api, task_lookahead_days=7, change_store=change_store, children_guids=["a", "b"]
    )
    coordinator.data = await coordinator._async_update_data()
    for guid in ("a", "b"):
        set_change(
            change_store.state,
            guid,
            1,
            firefly_due=_today(),
            new_due=_today() + timedelta(days=5),
            reason=None,
            now=datetime.now(),
        )

    async def tasks_for(student_guid):
        if student_guid == "b":
            raise FireflyConnectionError("down")
        return [_dated_task(1, 2)]  # the school moved child a's task

    mock_api.get_tasks.side_effect = tasks_for
    data = await coordinator._async_update_data()

    assert list(data.children) == ["a"]
    assert task_record(change_store.state, "a", 1)["school_changes"] != []
    assert task_record(change_store.state, "b", 1)["active"] is not None
    assert task_record(change_store.state, "b", 1)["school_changes"] == []
    assert list(coordinator._last_raw) == ["a"]


@pytest.mark.asyncio
async def test_every_child_failing_fails_the_update_and_leaves_store_and_last_fetch(
    hass: HomeAssistant, mock_api, change_store
):
    """If every child's fetch fails the update fails, and no dates are observed or last fetch replaced."""
    from custom_components.firefly_cloud.task_changes import set_change, task_record

    mock_api.get_tasks.side_effect = None
    mock_api.get_tasks.return_value = [_dated_task(1, 0)]
    coordinator = FireflyUpdateCoordinator(
        hass=hass, api=mock_api, task_lookahead_days=7, change_store=change_store, children_guids=["a", "b"]
    )
    coordinator.data = await coordinator._async_update_data()
    set_change(
        change_store.state,
        "a",
        1,
        firefly_due=_today(),
        new_due=_today() + timedelta(days=5),
        reason=None,
        now=datetime.now(),
    )
    last_raw = {guid: dict(raw) for guid, raw in coordinator._last_raw.items()}

    mock_api.get_tasks.side_effect = FireflyConnectionError("down")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()

    assert task_record(change_store.state, "a", 1)["active"] is not None
    assert task_record(change_store.state, "a", 1)["school_changes"] == []
    assert coordinator._last_raw == last_raw


@pytest.mark.asyncio
async def test_rebuild_during_outage_keeps_entities_unavailable(hass: HomeAssistant, mock_api, change_store):
    """A change saved while Firefly is down is applied, but doesn't mark the stale data as a successful update."""
    from unittest.mock import MagicMock

    from custom_components.firefly_cloud.task_changes import set_change

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, -1, "Late")])
    coordinator.last_update_success = False  # the last poll failed
    coordinator.async_set_updated_data = MagicMock()
    coordinator.async_update_listeners = MagicMock()
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today() - timedelta(days=1),
        new_due=_today(),
        reason=None,
        now=datetime.now(),
    )

    await coordinator.async_rebuild_from_last_fetch()

    coordinator.async_set_updated_data.assert_not_called()
    coordinator.async_update_listeners.assert_called_once()
    assert coordinator.last_update_success is False
    assert _titles(_child(coordinator.data).due_today(_today())) == ["Late"]


@pytest.mark.asyncio
async def test_subjects_survive_holidays(hass: HomeAssistant, mock_api, change_store):
    """Class subjects seen during term are remembered, so tasks keep their subject when the timetable is empty."""
    task = {"id": 1, "title": "A", "dueDate": firefly_due(2), "addressees": [{"name": "Class PABC1 B"}]}
    mock_api.get_tasks.return_value = [task]
    mock_api.get_events.return_value = [
        {
            "start": "2026-11-16T21:55:00Z",
            "end": "2026-11-16T22:55:00Z",
            "subject": "Year 8 Performing Arts",
            "description": "PABC1 B\nAttendees: Unknown",
        }
    ]
    coordinator = await _coordinator_with(hass, mock_api, change_store, [task])

    mock_api.get_events.return_value = []  # holidays
    [processed] = _child(await coordinator._async_update_data()).tasks

    assert processed.subject == "Year 8 Performing Arts"


@pytest.mark.asyncio
async def test_coordinator_data_is_firefly_data(hass: HomeAssistant, mock_api, change_store):
    """After a refresh the coordinator holds typed data."""
    from custom_components.firefly_cloud.models import FireflyData, Task

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, 2)])

    assert isinstance(coordinator.data, FireflyData)
    [guid] = coordinator.data.children
    assert isinstance(coordinator.data.child(guid).tasks[0], Task)


@pytest.mark.asyncio
async def test_rebuild_twice_is_stable(hass: HomeAssistant, mock_api, change_store):
    """Rebuilding re-applies changes to the cached raw data without altering it."""
    from unittest.mock import MagicMock

    from custom_components.firefly_cloud.task_changes import set_change

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, -1, "Late")])
    coordinator.async_update_listeners = MagicMock()
    [guid] = coordinator.data.children
    set_change(
        change_store.state,
        guid,
        1,
        firefly_due=_today() - timedelta(days=1),
        new_due=_today() + timedelta(days=2),
        reason="x",
        now=datetime.now(),
    )

    raw_before = copy.deepcopy(coordinator._last_raw)

    await coordinator.async_rebuild_from_last_fetch()
    first = coordinator.data.children
    await coordinator.async_rebuild_from_last_fetch()

    assert coordinator.data.children == first
    assert first[guid].tasks[0].due == _today() + timedelta(days=2)
    assert coordinator._last_raw == raw_before


@pytest.mark.asyncio
async def test_empty_fetch_keeps_changes(hass: HomeAssistant, mock_api, change_store):
    """A refresh where Firefly returns no tasks at all (a glitch) doesn't wipe the dashboard changes."""
    from custom_components.firefly_cloud.task_changes import set_change, task_record

    coordinator = await _coordinator_with(hass, mock_api, change_store, [_dated_task(1, 0)])
    child_guid = next(iter(coordinator.data.children))
    set_change(
        change_store.state,
        child_guid,
        1,
        firefly_due=_today(),
        new_due=_today() + timedelta(days=3),
        reason="x",
        now=datetime.now(),
    )

    mock_api.get_tasks.return_value = []
    await coordinator._async_update_data()
    mock_api.get_tasks.return_value = [_dated_task(1, 0)]
    child = _child(await coordinator._async_update_data())

    assert task_record(change_store.state, child_guid, 1)["active"]["reason"] == "x"
    assert child.tasks[0].due_date_changed is True
