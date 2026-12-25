"""Pure scheduling rules: which task is due now. No clock, IO or asyncio here.

Times are local wall-clock times. A daily task whose time already passed today
still runs once today; days on which the app was closed are not made up for.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

# Lobby chores: short, and safe to run between two maps of a farming loop.
LOBBY_COMMANDS = ("claim_mail", "claim_afk", "lobby_rewards")
# These take over the session, so they only start when nothing else runs.
EXCLUSIVE_COMMANDS = ("start_auto",)
SCHEDULABLE_COMMANDS = (*LOBBY_COMMANDS, *EXCLUSIVE_COMMANDS)

MIN_INTERVAL_MINUTES = 5
MAX_INTERVAL_MINUTES = 24 * 60
RETRY_DELAY = timedelta(minutes=10)
MAX_ATTEMPTS = 3
TIME_PATTERN = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


@dataclass(frozen=True)
class ScheduleTask:
    """Run ``command`` daily at ``at`` ("HH:MM"), or every ``every_minutes``."""

    id: str
    command: str
    at: str | None = None
    every_minutes: int | None = None
    enabled: bool = True

    def __post_init__(self) -> None:
        if self.command not in SCHEDULABLE_COMMANDS:
            raise ValueError(f"Command cannot be scheduled: {self.command!r}.")
        if (self.at is None) == (self.every_minutes is None):
            raise ValueError("Set exactly one of at and every_minutes.")
        if self.at is not None and not TIME_PATTERN.fullmatch(self.at):
            raise ValueError(f"Time must look like 07:30; got {self.at!r}.")
        if self.every_minutes is not None and not (
            MIN_INTERVAL_MINUTES <= self.every_minutes <= MAX_INTERVAL_MINUTES
        ):
            raise ValueError(
                f"Interval must be {MIN_INTERVAL_MINUTES}-{MAX_INTERVAL_MINUTES} minutes."
            )


@dataclass(frozen=True)
class TaskRecord:
    """Persisted history of one task."""

    # When the task last succeeded or gave up.
    last_done: datetime | None = None
    last_ok: bool = True
    failures: int = 0
    last_failure: datetime | None = None


def slot_start(task: ScheduleTask, record: TaskRecord, now: datetime) -> datetime | None:
    """Start of the period which still needs a run, or None if nothing is due."""
    last_done = record.last_done
    if last_done is not None and last_done > now:
        last_done = None  # The clock was moved back.
    if task.at is not None:
        hour, minute = map(int, task.at.split(":"))
        start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if now < start or (last_done is not None and last_done >= start):
            return None
        return start
    assert task.every_minutes is not None
    if last_done is None:
        return datetime.min
    start = last_done + timedelta(minutes=task.every_minutes)
    return start if now >= start else None


def is_due(task: ScheduleTask, record: TaskRecord, now: datetime) -> bool:
    if not task.enabled or slot_start(task, record, now) is None:
        return False
    if record.failures and record.last_failure is not None:
        waited = now - record.last_failure
        return not timedelta(0) <= waited < RETRY_DELAY
    return True


def record_run(
    task: ScheduleTask, record: TaskRecord, now: datetime, *, ok: bool
) -> TaskRecord:
    """History after a run; the third failure in one period gives up on it."""
    if ok:
        return TaskRecord(last_done=now)
    start = slot_start(task, record, now)
    stale = (
        record.last_failure is None or start is None or record.last_failure < start
    )
    failures = 1 if stale else record.failures + 1
    if failures >= MAX_ATTEMPTS:
        return TaskRecord(last_done=now, last_ok=False)
    return replace(record, failures=failures, last_failure=now)


def due_tasks(
    tasks: tuple[ScheduleTask, ...],
    records: Mapping[str, TaskRecord],
    now: datetime,
    *,
    lobby_only: bool,
) -> list[ScheduleTask]:
    """Due tasks in listed order; exclusive ones last so that chores come first."""
    due = [
        task
        for task in tasks
        if is_due(task, records.get(task.id, TaskRecord()), now)
        and not (lobby_only and task.command in EXCLUSIVE_COMMANDS)
    ]
    return sorted(due, key=lambda task: task.command in EXCLUSIVE_COMMANDS)
