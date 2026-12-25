from datetime import datetime, timedelta
from unittest import TestCase

from hauntedroom.runner.default_commands import FLOW_DEFINITIONS
from hauntedroom.service.schedule import (
    SCHEDULABLE_COMMANDS,
    ScheduleTask,
    TaskRecord,
    due_tasks,
    is_due,
    record_run,
)

DAILY = ScheduleTask("d", "claim_mail", at="08:00")
HOURLY = ScheduleTask("h", "claim_afk", every_minutes=60)
NOON = datetime(2026, 1, 2, 12, 0)


class ScheduleTest(TestCase):
    def test_every_schedulable_command_exists(self):
        self.assertLessEqual(set(SCHEDULABLE_COMMANDS), set(FLOW_DEFINITIONS))

    def test_daily_runs_once_after_its_time(self):
        self.assertFalse(is_due(DAILY, TaskRecord(), datetime(2026, 1, 2, 7, 59)))
        self.assertTrue(is_due(DAILY, TaskRecord(), NOON))
        done = record_run(DAILY, TaskRecord(), NOON, ok=True)
        self.assertFalse(is_due(DAILY, done, NOON + timedelta(hours=11)))
        self.assertFalse(is_due(DAILY, done, datetime(2026, 1, 3, 7, 0)))
        self.assertTrue(is_due(DAILY, done, datetime(2026, 1, 3, 8, 0)))

    def test_running_before_the_time_does_not_count_for_today(self):
        early = TaskRecord(last_done=datetime(2026, 1, 2, 6, 0))
        self.assertTrue(is_due(DAILY, early, NOON))

    def test_interval_counts_from_the_last_run(self):
        self.assertTrue(is_due(HOURLY, TaskRecord(), NOON))
        done = record_run(HOURLY, TaskRecord(), NOON, ok=True)
        self.assertFalse(is_due(HOURLY, done, NOON + timedelta(minutes=59)))
        self.assertTrue(is_due(HOURLY, done, NOON + timedelta(minutes=60)))

    def test_retries_twice_then_waits_for_the_next_period(self):
        for task in (DAILY, HOURLY):
            with self.subTest(task=task.id):
                record, now = TaskRecord(), NOON
                for _ in range(2):
                    record = record_run(task, record, now, ok=False)
                    self.assertFalse(is_due(task, record, now + timedelta(minutes=9)))
                    now += timedelta(minutes=10)
                    self.assertTrue(is_due(task, record, now))
                record = record_run(task, record, now, ok=False)
                self.assertFalse(record.last_ok)
                self.assertFalse(is_due(task, record, now + timedelta(minutes=30)))
                self.assertTrue(is_due(task, record, now + timedelta(days=1)))

    def test_yesterdays_failures_do_not_use_up_todays_attempts(self):
        record = TaskRecord(failures=2, last_failure=NOON - timedelta(days=1))
        self.assertEqual(record_run(DAILY, record, NOON, ok=False).failures, 1)

    def test_clock_moved_back_does_not_block_a_task(self):
        future = TaskRecord(last_done=NOON + timedelta(days=30))
        self.assertTrue(is_due(DAILY, future, NOON))
        self.assertTrue(is_due(HOURLY, future, NOON))

    def test_due_list_puts_farming_last_and_can_leave_it_out(self):
        farm = ScheduleTask("f", "start_auto", at="00:00")
        off = ScheduleTask("o", "claim_mail", at="00:00", enabled=False)
        tasks = (farm, off, DAILY, HOURLY)
        self.assertEqual(
            due_tasks(tasks, {}, NOON, lobby_only=False), [DAILY, HOURLY, farm]
        )
        self.assertEqual(due_tasks(tasks, {}, NOON, lobby_only=True), [DAILY, HOURLY])

    def test_rejects_invalid_tasks(self):
        for kwargs in (
            {"command": "research", "at": "08:00"},
            {"command": "claim_mail"},
            {"command": "claim_mail", "at": "08:00", "every_minutes": 60},
            {"command": "claim_mail", "at": "24:00"},
            {"command": "claim_mail", "at": "8:00"},
            {"command": "claim_mail", "every_minutes": 1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ScheduleTask("x", **kwargs)
