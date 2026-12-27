"""Tests for finding a task's subject."""

import pytest

from custom_components.firefly_cloud.subjects import class_subjects, normalise, title_subject, with_subjects

TIMETABLE = {"mus1 b": "Year 8 Music", "inq8 b": "Year 8 Inquiry", "sci2 b": "Year 8 Science"}


def _week_event(code, subject):
    return {"subject": subject, "description": f"{code}\nAttendees: Unknown, Unknown"}


def test_normalise():
    """Codes and names compare ignoring case and spacing."""
    assert normalise("  MUS1   B ") == "mus1 b"


def test_class_subjects_from_lesson_descriptions():
    """Each class code (first line of a lesson's description) maps to its lesson's subject, normalised."""
    events = [
        _week_event("MUS1 B", "Year 8 Music"),
        _week_event("MUS1  b", "Something else"),
        {"subject": "No description"},
        {"description": "NOSUBJ A"},
    ]
    assert class_subjects(events) == {"mus1 b": "Year 8 Music"}


def test_subject_found_from_class_in_timetable():
    """Tasks have no subject; the class they were set for is matched to the timetable's subject."""
    tasks = [
        {"id": 1, "title": "A", "addressees": [{"name": "Class MUS1 B", "isGroup": True}]},
        {"id": 2, "title": "B", "addressees": [{"name": "Class INQ8 E"}, {"name": "class  inq8 b"}]},
        {"id": 3, "title": "C", "addressees": [{"name": "A Student", "isGroup": False}]},
        {"id": 4, "title": "D", "subject": {"name": "History"}, "addressees": [{"name": "Class MUS1 B"}]},
        {"id": 5, "title": "E"},
        {"id": 6, "title": "F", "subject": "", "addressees": [{"name": "Class MUS1 B"}]},
        {"id": 7, "title": "G", "subject": None, "addressees": [{"name": "Class MUS1 B"}]},
    ]
    result = with_subjects(tasks, TIMETABLE)
    assert [t.get("subject") for t in result] == [
        "Year 8 Music",
        "Year 8 Inquiry",
        None,
        {"name": "History"},
        None,
        "Year 8 Music",
        "Year 8 Music",
    ]
    assert "subject" not in tasks[0]  # the raw fetch is left as it was


@pytest.mark.parametrize(
    ("title", "subject"),
    [
        ("Inquiry: Personal Project (Robot Lab)", "Year 8 Inquiry"),
        ("8 Inquiry: Project Round 2", "Year 8 Inquiry"),
        ("Year 8 Science: Forces", "Year 8 Science"),
        ("inquiry : lowercase and spaced", "Year 8 Inquiry"),
        ("Year 8 Inquiry: full name", "Year 8 Inquiry"),
        # Not subjects on the timetable
        ("Homework: read ch 3", None),
        ("Reminder: bring kit", None),
        ("Week 3: vocab", None),
        ("Task 1: Essay", None),
        ("Hand in by 3:30pm", None),
        ("See https://example.com/x", None),
        ("Year 8: Maths quiz", None),
        ("Music Technology: Composition", None),
        ("Read chapter 3", None),
        (": no prefix", None),
        (None, None),
    ],
)
def test_title_subject_only_when_on_the_timetable(title, subject):
    """A "Subject: task" prefix counts only if it names a subject on the timetable (ignoring "Year N")."""
    assert title_subject(title, TIMETABLE.values()) == subject


def test_title_subject_without_timetable():
    """With no timetable subjects known, no title prefix is trusted."""
    assert title_subject("Inquiry: Robot Lab", []) is None


def test_title_prefix_used_without_class_match():
    """Without a class on the timetable, a matching title prefix gives the subject."""
    tasks = [{"id": 1, "title": "Inquiry: Robot Lab", "addressees": [{"name": "A Student"}]}]
    assert with_subjects(tasks, TIMETABLE)[0]["subject"] == "Year 8 Inquiry"


def test_class_match_wins_over_title_prefix():
    """The class's timetable subject is preferred to the title prefix."""
    tasks = [{"id": 1, "title": "Inquiry: Podcasting", "addressees": [{"name": "Class MUS1 B"}]}]
    [task] = with_subjects(tasks, TIMETABLE)
    assert task["subject"] == "Year 8 Music"
