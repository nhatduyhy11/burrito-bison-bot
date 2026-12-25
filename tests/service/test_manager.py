"""Worker threads, schedules and several accounts, with a fake browser."""
import asyncio
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from hauntedroom.core.runtime import FlowControl, flow_checkpoint, run_safe_point
from hauntedroom.runner.commands import FlowCommand, ResolvedFlow
from hauntedroom.service import worker as worker_module
from hauntedroom.service.accounts import Account, AccountStore
from hauntedroom.service.bot import BotService
from hauntedroom.service.manager import LOG_LINES_KEPT, LogBuffer, SessionManager
from hauntedroom.service.models import BrowserState, FlowState
from hauntedroom.service.schedule import ScheduleTask
from hauntedroom.service.worker import SessionWorker


class Emitter:
    def on(self, *_):
        return None


def flow(name, run):
    return FlowCommand(name, name, name, lambda *_: ResolvedFlow([], run), FlowControl)


class Harness:
    """Shared by all fake sessions; records what ran and where."""

    def __init__(self):
        self.now = datetime(2026, 1, 2, 12, 0)
        self.calls = []
        self.threads = {}
        self.lobby = True
        self.fail = False
        self.opening = self.most_opening = 0
        self.rounds = 0

    @asynccontextmanager
    async def open_browser(self, options):
        self.opening += 1
        self.most_opening = max(self.most_opening, self.opening)
        await asyncio.sleep(0.02)
        self.opening -= 1
        self.threads[options.profile_dir.name] = threading.get_ident()
        yield Emitter(), Emitter()

    async def lobby_ready(self, _page):
        return self.lobby

    async def chore(self, _page, _control, _debug):
        self.calls.append("claim_mail")
        if self.fail:
            raise TimeoutError("no lobby")
        return True

    async def farm(self, _page, control, _debug):
        self.calls.append("start_auto")
        while await flow_checkpoint(control):
            await asyncio.sleep(0.01)
            await run_safe_point(control)
            self.rounds += 1

    def service(self, options, on_state):
        return BotService(
            options,
            on_state,
            commands={
                "claim_mail": flow("claim_mail", self.chore),
                "start_auto": flow("start_auto", self.farm),
            },
            screen_commands={},
            open_browser=self.open_browser,
        )

    def worker(self, options, **kwargs):
        return SessionWorker(
            options,
            service_factory=self.service,
            lobby_ready=self.lobby_ready,
            now=lambda: self.now,
            **kwargs,
        )


class Listener:
    def on_state(self, account_id, state):
        pass

    def on_record(self, account_id):
        pass


class LogBufferTest(TestCase):
    def test_reads_only_new_lines_and_forgets_old_ones(self):
        log = LogBuffer()
        log.append("a")
        position, lines = log.read()
        self.assertEqual(lines, ["a"])
        self.assertEqual(log.read(position), (1, []))
        for index in range(LOG_LINES_KEPT + 5):
            log.append(str(index))
        position, lines = log.read(position)
        self.assertEqual((len(lines), lines[0]), (LOG_LINES_KEPT, "5"))
        log.clear()
        log.append("z")
        self.assertEqual(log.read(position)[1], ["z"])


class SessionManagerTest(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        poll = patch.object(worker_module, "SCHEDULE_POLL_SECONDS", 0.02)
        poll.start()
        self.addCleanup(poll.stop)
        self.harness = Harness()
        self.store = AccountStore(self.dir)
        self.manager = SessionManager(self.store, Listener(), self.harness.worker)
        self.addCleanup(self.manager.shutdown)

    def add(self, name, *schedule):
        self.manager.save_account(
            Account(name, name, str(self.dir / name), schedule=tuple(schedule))
        )

    def until(self, condition):
        deadline = time.monotonic() + 5
        while not condition():
            if time.monotonic() > deadline:
                self.fail("condition not reached")
            time.sleep(0.01)

    def open(self, name):
        self.assertTrue(self.manager.worker(name).start_browser().result(5))

    def browser(self, name):
        return self.manager.state(name).browser

    def test_accounts_run_in_parallel_on_their_own_threads(self):
        for name in ("a", "b", "c"):
            self.add(name)
        self.manager.open_all()
        self.until(lambda: all(self.browser(n) is BrowserState.READY for n in "abc"))
        self.assertEqual(self.harness.most_opening, 1, "must open one by one")
        self.assertEqual(len(set(self.harness.threads.values())), 3)
        for name in "ab":
            self.assertTrue(
                self.manager.worker(name).start_flow("start_auto").result(5)
            )
        self.manager.worker("a").stop_flow().result(5)
        self.assertEqual(self.manager.state("a").flow, FlowState.IDLE)
        self.assertEqual(self.manager.state("b").flow, FlowState.RUNNING)
        self.assertTrue(self.manager.shutdown())
        self.assertEqual(self.browser("b"), BrowserState.CLOSED)

    def test_open_account_cannot_be_edited_or_removed(self):
        self.add("a")
        self.open("a")
        with self.assertRaisesRegex(ValueError, "Close the browser"):
            self.add("a")
        with self.assertRaisesRegex(ValueError, "Close the browser"):
            self.manager.remove_account("a")
        self.manager.worker("a").close_browser().result(5)
        self.manager.remove_account("a")
        self.assertEqual(self.store.accounts, ())

    def test_due_task_runs_once_when_idle_and_is_remembered(self):
        self.add("a", ScheduleTask("t", "claim_mail", at="08:00"))
        self.open("a")
        self.until(lambda: self.store.records("a"))
        time.sleep(0.1)
        self.assertEqual(self.harness.calls, ["claim_mail"])
        saved = AccountStore(self.dir).records("a")["t"]
        self.assertEqual(saved.last_done, self.harness.now)

    def test_waits_for_the_lobby_without_counting_a_failure(self):
        self.harness.lobby = False
        self.add("a", ScheduleTask("t", "claim_mail", at="08:00"))
        self.open("a")
        time.sleep(0.1)
        self.assertEqual((self.harness.calls, self.store.records("a")), ([], {}))
        self.harness.lobby = True
        self.until(lambda: self.harness.calls == ["claim_mail"])

    def test_chore_runs_between_rounds_of_a_farming_loop(self):
        self.add("a")
        self.open("a")
        self.manager.worker("a").start_flow("start_auto").result(5)
        self.manager.set_schedule(
            "a", (ScheduleTask("t", "claim_mail", every_minutes=60),)
        )
        self.until(lambda: self.store.records("a"))
        self.assertEqual(self.harness.calls, ["start_auto", "claim_mail"])
        self.harness.now += timedelta(hours=1)
        self.until(lambda: self.harness.calls.count("claim_mail") == 2)
        self.assertEqual(self.manager.state("a").command, "start_auto")

    def test_failed_chore_does_not_stop_farming(self):
        self.harness.fail = True
        self.harness.lobby = False
        self.add("a", ScheduleTask("t", "claim_mail", every_minutes=60))
        self.open("a")
        self.manager.worker("a").start_flow("start_auto").result(5)
        self.until(lambda: self.store.records("a"))
        rounds = self.harness.rounds
        self.until(lambda: self.harness.rounds > rounds + 3)
        self.assertEqual(self.store.records("a")["t"].failures, 1)
        self.assertEqual(self.harness.calls.count("claim_mail"), 1)
        self.assertEqual(self.manager.state("a").flow, FlowState.RUNNING)

    def test_scheduled_farming_starts_after_chores_and_keeps_running(self):
        self.add(
            "a",
            ScheduleTask("f", "start_auto", at="08:00"),
            ScheduleTask("t", "claim_mail", at="08:00"),
        )
        self.open("a")
        self.until(lambda: self.manager.state("a").command == "start_auto")
        self.assertEqual(self.harness.calls, ["claim_mail", "start_auto"])

    def test_disabled_schedule_does_nothing(self):
        self.add("a", ScheduleTask("t", "claim_mail", at="08:00", enabled=False))
        self.open("a")
        time.sleep(0.1)
        self.assertEqual(self.harness.calls, [])
