import pytest

from app.core.enums import TaskStatus, VALID_STATUS_TRANSITIONS


def test_pending_can_move_to_in_progress():
    assert TaskStatus.IN_PROGRESS in VALID_STATUS_TRANSITIONS[TaskStatus.PENDING]


def test_in_progress_can_move_to_completed():
    assert TaskStatus.COMPLETED in VALID_STATUS_TRANSITIONS[TaskStatus.IN_PROGRESS]


def test_completed_is_terminal():
    assert VALID_STATUS_TRANSITIONS[TaskStatus.COMPLETED] == set()


def test_pending_cannot_jump_to_completed():
    assert TaskStatus.COMPLETED not in VALID_STATUS_TRANSITIONS[TaskStatus.PENDING]


def test_in_progress_cannot_go_back_to_pending():
    assert TaskStatus.PENDING not in VALID_STATUS_TRANSITIONS[TaskStatus.IN_PROGRESS]
