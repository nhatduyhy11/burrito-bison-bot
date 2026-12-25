"""Own one ``SessionWorker`` per account. Used by the UI; contains no Qt code.

Methods belong to one owner thread (the UI thread). Listener callbacks arrive on
worker threads.
"""
from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from hauntedroom.service.accounts import Account, AccountStore, canonical_profile
from hauntedroom.service.models import BrowserState, SessionState
from hauntedroom.service.schedule import ScheduleTask, TaskRecord
from hauntedroom.service.worker import SessionWorker

LOG_LINES_KEPT = 2_000


class SessionListener(Protocol):
    def on_state(self, account_id: str, state: SessionState) -> None: ...

    def on_record(self, account_id: str) -> None: ...


class LogBuffer:
    """The latest lines of one session; written by its worker, read by the UI."""

    def __init__(self) -> None:
        self._lines: deque[str] = deque(maxlen=LOG_LINES_KEPT)
        self._total = 0
        self._lock = threading.Lock()

    def append(self, line: str) -> None:
        with self._lock:
            self._lines.append(line)
            self._total += 1

    def read(self, after: int = 0) -> tuple[int, list[str]]:
        """Lines written after position ``after``, and the new position."""
        with self._lock:
            fresh = min(self._total - after, len(self._lines))
            return self._total, list(self._lines)[len(self._lines) - fresh :]

    def clear(self) -> None:
        with self._lock:
            self._lines.clear()


class SessionManager:
    def __init__(
        self,
        store: AccountStore,
        listener: SessionListener,
        worker_factory: Callable[..., SessionWorker] = SessionWorker,
    ) -> None:
        self.store = store
        self._listener = listener
        self._worker_factory = worker_factory
        self._workers: dict[str, SessionWorker] = {}
        self._states: dict[str, SessionState] = {}
        self._logs: dict[str, LogBuffer] = {}
        self._leases: dict[str, str] = {}

    def state(self, account_id: str) -> SessionState:
        return self._states.get(account_id, SessionState())

    def log(self, account_id: str) -> LogBuffer:
        return self._logs.setdefault(account_id, LogBuffer())

    def worker(self, account_id: str) -> SessionWorker:
        """The account's worker, created on first use."""
        existing = self._workers.get(account_id)
        if existing is not None:
            return existing
        account = self.store.get(account_id)
        lease = canonical_profile(account.profile_dir)
        if self._leases.get(lease, account_id) != account_id:
            raise ValueError("This profile is already used by another account.")

        def on_state(state: SessionState) -> None:
            self._states[account_id] = state
            self._listener.on_state(account_id, state)

        log = self.log(account_id)

        def on_log(line: str) -> None:
            log.append(f"{datetime.now():%H:%M:%S}  {line}")

        def on_record(task_id: str, record: TaskRecord) -> None:
            self.store.set_record(account_id, task_id, record)
            self._listener.on_record(account_id)

        worker = self._worker_factory(
            account.launch_options(),
            on_state=on_state,
            on_log=on_log,
            on_record=on_record,
            schedule=account.schedule,
            records=self.store.records(account_id),
        )
        self._leases[lease] = account_id
        self._workers[account_id] = worker
        return worker

    def _is_active(self, account_id: str) -> bool:
        return not self.state(account_id).can_open_browser

    def save_account(self, account: Account) -> None:
        """Add or edit an account. The browser must be closed when editing."""
        if self._is_active(account.id):
            raise ValueError("Close the browser before editing this account.")
        self.store.save(account)
        self._drop_worker(account.id)

    def remove_account(self, account_id: str) -> None:
        if self._is_active(account_id):
            raise ValueError("Close the browser before removing this account.")
        self.store.remove(account_id)
        self._drop_worker(account_id)
        self._states.pop(account_id, None)
        self._logs.pop(account_id, None)

    def set_schedule(self, account_id: str, schedule: tuple[ScheduleTask, ...]) -> None:
        self.store.set_schedule(account_id, schedule)
        if account_id in self._workers:
            self._workers[account_id].set_schedule(schedule)

    def _drop_worker(self, account_id: str) -> None:
        worker = self._workers.pop(account_id, None)
        self._leases = {k: v for k, v in self._leases.items() if v != account_id}
        if worker is not None:
            worker.begin_shutdown()
            worker.join()

    def open_all(self) -> None:
        """Open every closed browser one after another, not all at once."""
        waiting = deque(
            self.worker(account.id)
            for account in self.store.accounts
            if not self._is_active(account.id)
        )

        def open_next(_done: object = None) -> None:
            if waiting:
                try:
                    waiting.popleft().start_browser().add_done_callback(open_next)
                except RuntimeError:
                    waiting.clear()  # The app is shutting down.

        open_next()

    def stop_all_flows(self) -> None:
        for worker in self._workers.values():
            worker.stop_flow()

    def close_all(self) -> None:
        for account_id, worker in self._workers.items():
            if self.state(account_id).browser in (
                BrowserState.READY,
                BrowserState.STARTING,
            ):
                worker.close_browser()

    def shutdown(self) -> bool:
        """Close everything in parallel; returns whether all sessions ended."""
        workers = list(self._workers.values())
        for worker in workers:
            worker.begin_shutdown()
        # Join every worker, even after one of them timed out.
        ended = [worker.join() for worker in workers]
        return all(ended)
