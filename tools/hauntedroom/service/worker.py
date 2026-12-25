"""Run one account's ``BotService`` on its own thread and drive its schedule.

One thread and asyncio loop per account keeps OpenCV work of one account from
delaying the others or the UI. Public methods may be called from any thread and
return at once; callbacks arrive on the worker thread.
"""
from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable, Coroutine, Mapping
from concurrent.futures import Future
from datetime import datetime

from hauntedroom.core.runtime import FlowControl
from hauntedroom.flows.lobby_rewards import is_lobby_ready
from hauntedroom.service.bot import BotService
from hauntedroom.service.log_router import LineSink, SessionLog
from hauntedroom.service.models import LaunchOptions, SessionState
from hauntedroom.service.schedule import (
    LOBBY_COMMANDS,
    ScheduleTask,
    TaskRecord,
    due_tasks,
    record_run,
)

SCHEDULE_POLL_SECONDS = 5.0
SHUTDOWN_TIMEOUT_SECONDS = 60.0


class SessionWorker:
    def __init__(
        self,
        options: LaunchOptions,
        *,
        on_state: Callable[[SessionState], None],
        on_log: LineSink,
        on_record: Callable[[str, TaskRecord], None],
        schedule: tuple[ScheduleTask, ...] = (),
        records: Mapping[str, TaskRecord] | None = None,
        service_factory: Callable[..., BotService] = BotService,
        lobby_ready=is_lobby_ready,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._on_record = on_record
        self._schedule = schedule
        self._records = dict(records or {})
        self._lobby_ready = lobby_ready
        self._now = now
        self._log = SessionLog(on_log)
        self._loop = asyncio.new_event_loop()
        self._service = service_factory(options, on_state)
        self._service.safe_point = self._run_chores_between_rounds
        self._closed = False
        self._thread = threading.Thread(
            target=self._run, name=f"session-{options.profile_dir.name}", daemon=True
        )
        self._thread.start()

    def _run(self) -> None:
        self._log.activate()
        asyncio.set_event_loop(self._loop)
        scheduler = self._loop.create_task(self._schedule_loop())
        try:
            self._loop.run_forever()
        finally:
            scheduler.cancel()
            self._loop.run_until_complete(
                asyncio.gather(scheduler, return_exceptions=True)
            )
            self._loop.run_until_complete(self._loop.shutdown_asyncgens())
            self._loop.close()

    def _submit(self, coroutine: Coroutine[object, object, object]) -> Future:
        if self._closed:
            coroutine.close()
            raise RuntimeError("The session is shut down.")

        async def logged() -> object:
            self._log.activate()
            try:
                return await coroutine
            except Exception as error:
                print(f"Command failed: {error}", flush=True)
                raise

        return asyncio.run_coroutine_threadsafe(logged(), self._loop)

    def _submit_call(self, call: Callable[[], object]) -> Future:
        async def run() -> object:
            return call()

        return self._submit(run())

    # Commands ----------------------------------------------------------------

    def start_browser(self) -> Future:
        return self._submit(self._service.start_browser())

    def close_browser(self) -> Future:
        return self._submit(self._service.close_browser())

    def start_flow(self, command_key: str) -> Future:
        return self._submit_call(lambda: self._service.start_flow(command_key))

    def detect_and_start(self) -> Future:
        return self._submit(self._service.detect_and_start())

    def pause(self) -> Future:
        return self._submit_call(self._service.pause)

    def resume(self) -> Future:
        return self._submit_call(self._service.resume)

    def pause_at_boss(self, *, final_only: bool) -> Future:
        return self._submit_call(
            lambda: self._service.pause_at_boss(final_only=final_only)
        )

    def stop_flow(self) -> Future:
        return self._submit(self._service.stop_flow())

    def capture(self) -> Future:
        return self._submit(self._service.capture())

    def set_schedule(self, schedule: tuple[ScheduleTask, ...]) -> Future:
        def apply() -> None:
            self._schedule = schedule

        return self._submit_call(apply)

    def begin_shutdown(self) -> None:
        """Start closing the browser; ``join`` waits for the end."""
        if self._closed:
            return
        closing = self._submit(self._service.close_browser())
        self._closed = True
        closing.add_done_callback(
            lambda _: self._loop.call_soon_threadsafe(self._loop.stop)
        )

    def join(self, timeout: float = SHUTDOWN_TIMEOUT_SECONDS) -> bool:
        self._thread.join(timeout)
        return not self._thread.is_alive()

    # Schedule ----------------------------------------------------------------

    def _finish(self, task: ScheduleTask, *, ok: bool) -> None:
        now = self._now()
        record = record_run(task, self._records.get(task.id, TaskRecord()), now, ok=ok)
        self._records[task.id] = record
        self._on_record(task.id, record)
        if not ok:
            gave_up = record.last_done == now
            print(
                f"[schedule] {task.command} failed; "
                f"{'skipping until the next time' if gave_up else 'will retry later'}.",
                flush=True,
            )

    async def _schedule_loop(self) -> None:
        self._log.activate()
        while True:
            await asyncio.sleep(SCHEDULE_POLL_SECONDS)
            try:
                await self.run_due_when_idle()
            except Exception as error:
                print(f"[schedule] error: {error}", flush=True)

    async def run_due_when_idle(self) -> None:
        """Start the next due task if the session sits idle in the lobby."""
        service = self._service
        if not service.state.can_start_flow:
            return
        due = due_tasks(self._schedule, self._records, self._now(), lobby_only=False)
        if not due or not await self._lobby_ready(service.page):
            return  # Not logged in, or a manual battle is open: try again later.
        task = due[0]
        if not service.state.can_start_flow:
            return
        print(f"[schedule] running {task.command}.", flush=True)
        if not service.start_flow(task.command):
            self._finish(task, ok=False)
        elif task.command in LOBBY_COMMANDS:
            self._finish(task, ok=await service.wait_flow())
        else:
            # A farming loop runs until it is stopped; starting it is the job.
            self._finish(task, ok=True)

    async def _run_chores_between_rounds(self, page, control: FlowControl) -> None:
        """Run due lobby chores inside a farming loop, between two maps."""
        due = due_tasks(self._schedule, self._records, self._now(), lobby_only=True)
        for task in due:
            if control.is_set():
                return
            print(f"[schedule] running {task.command} between maps.", flush=True)
            try:
                finished = await self._service.run_inline(task.command, control)
            except Exception as error:
                print(f"[schedule] {task.command}: {error}", flush=True)
                self._finish(task, ok=False)
            else:
                if finished:
                    self._finish(task, ok=True)
