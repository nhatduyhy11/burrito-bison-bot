"""Accounts of the desktop app: names, browser profiles and schedules.

An account is a persistent browser profile. The user logs in once in that browser;
passwords and tokens are never read or stored here.
"""
from __future__ import annotations

import json
import os
import re
import threading
import uuid
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from hauntedroom.core.cli import CN_URL, DEFAULT_BROWSER, VN_URL
from hauntedroom.paths import PROJECT_ROOT, USER_DATA_DIR, write_json_atomic
from hauntedroom.service.models import LaunchOptions
from hauntedroom.service.schedule import ScheduleTask, TaskRecord

SERVER_URLS = {"vn": VN_URL, "cn": CN_URL}
CUSTOM_SERVER = "custom"
BROWSERS = ("chrome", "msedge", "chromium")
FILE_VERSION = 1
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,40}")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def canonical_profile(path: str | Path) -> str:
    """Identity of a profile folder, equal for every spelling of its path."""
    path = Path(path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return os.path.normcase(str(path.resolve()))


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    profile_dir: str
    server: str = "vn"
    custom_url: str = ""
    browser: str = DEFAULT_BROWSER
    schedule: tuple[ScheduleTask, ...] = ()

    def __post_init__(self) -> None:
        if not ID_PATTERN.fullmatch(self.id):
            raise ValueError(f"Invalid account id: {self.id!r}.")
        if not self.name.strip():
            raise ValueError("Account name is empty.")
        if not self.profile_dir.strip():
            raise ValueError("Profile folder is empty.")
        if self.browser not in BROWSERS:
            raise ValueError(f"Unknown browser: {self.browser!r}.")
        if self.server == CUSTOM_SERVER:
            parts = urlsplit(self.custom_url)
            if parts.scheme not in ("http", "https") or not parts.netloc:
                raise ValueError("The game URL must start with http:// or https://.")
        elif self.server not in SERVER_URLS:
            raise ValueError(f"Unknown server: {self.server!r}.")
        ids = [task.id for task in self.schedule]
        if len(ids) != len(set(ids)):
            raise ValueError("Two schedule entries share one id.")

    @property
    def url(self) -> str:
        return self.custom_url if self.server == CUSTOM_SERVER else SERVER_URLS[self.server]

    def launch_options(self) -> LaunchOptions:
        return LaunchOptions(
            url=self.url,
            profile_dir=Path(canonical_profile(self.profile_dir)),
            browser=self.browser,
        )


def default_profile_dir(account_id: str) -> str:
    return str(USER_DATA_DIR / "profiles" / account_id)


def _account_from_json(data: dict[str, object]) -> Account:
    fields = dict(data)
    schedule = fields.pop("schedule", [])
    if not isinstance(schedule, list):
        raise TypeError("schedule must be a list.")
    return Account(
        **fields,  # type: ignore[arg-type]
        schedule=tuple(ScheduleTask(**task) for task in schedule),
    )


def check_unique_profiles(accounts: Iterable[Account]) -> None:
    owners: dict[str, str] = {}
    for account in accounts:
        key = canonical_profile(account.profile_dir)
        if key in owners:
            raise ValueError(
                f"{account.name!r} and {owners[key]!r} use the same profile folder."
            )
        owners[key] = account.name


class AccountStore:
    """``accounts.json`` plus the run history of schedules."""

    def __init__(self, directory: Path = USER_DATA_DIR) -> None:
        self._path = directory / "accounts.json"
        self._records_path = directory / "schedule_state.json"
        self.accounts: tuple[Account, ...] = self._load_accounts()
        self._records = self._load_records()
        # Worker threads record runs while the UI edits accounts.
        self._records_lock = threading.Lock()

    def _load_accounts(self) -> tuple[Account, ...]:
        """Raise on a damaged file: starting empty would overwrite the user's data."""
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return ()
        try:
            if data["version"] != FILE_VERSION:
                raise ValueError(f"unsupported version {data['version']!r}")
            accounts = tuple(_account_from_json(item) for item in data["accounts"])
            check_unique_profiles(accounts)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"{self._path}: {error}") from error
        return accounts

    def _load_records(self) -> dict[str, dict[str, TaskRecord]]:
        """History is disposable: when unreadable, tasks simply count as not run."""

        def parse(raw: dict[str, object]) -> TaskRecord:
            fields = dict(raw)
            for key in ("last_done", "last_failure"):
                value = fields.get(key)
                fields[key] = datetime.fromisoformat(str(value)) if value else None
            return TaskRecord(**fields)  # type: ignore[arg-type]

        try:
            data = json.loads(self._records_path.read_text(encoding="utf-8"))
            return {
                account_id: {task_id: parse(raw) for task_id, raw in tasks.items()}
                for account_id, tasks in data.items()
            }
        except FileNotFoundError:
            return {}
        except (AttributeError, OSError, TypeError, ValueError) as error:
            print(f"[schedule] history ignored: {error}", flush=True)
            return {}

    def _replace_all(self, accounts: tuple[Account, ...]) -> None:
        check_unique_profiles(accounts)
        write_json_atomic(
            self._path,
            {"version": FILE_VERSION, "accounts": [asdict(item) for item in accounts]},
        )
        self.accounts = accounts

    def get(self, account_id: str) -> Account:
        return next(item for item in self.accounts if item.id == account_id)

    def save(self, account: Account) -> None:
        """Add the account, or replace the one with the same id."""
        if any(item.id == account.id for item in self.accounts):
            self._replace_all(
                tuple(account if item.id == account.id else item for item in self.accounts)
            )
        else:
            self._replace_all((*self.accounts, account))

    def remove(self, account_id: str) -> None:
        """Forget the account. Its browser profile stays on disk."""
        self._replace_all(tuple(a for a in self.accounts if a.id != account_id))
        with self._records_lock:
            if self._records.pop(account_id, None) is not None:
                self._write_records()

    def set_schedule(self, account_id: str, schedule: tuple[ScheduleTask, ...]) -> None:
        self.save(replace(self.get(account_id), schedule=schedule))

    def records(self, account_id: str) -> dict[str, TaskRecord]:
        with self._records_lock:
            return dict(self._records.get(account_id, {}))

    def set_record(self, account_id: str, task_id: str, record: TaskRecord) -> None:
        with self._records_lock:
            self._records.setdefault(account_id, {})[task_id] = record
            self._write_records()

    def _write_records(self) -> None:
        write_json_atomic(
            self._records_path,
            {
                account_id: {
                    task_id: {
                        **asdict(record),
                        "last_done": record.last_done and record.last_done.isoformat(),
                        "last_failure": record.last_failure
                        and record.last_failure.isoformat(),
                    }
                    for task_id, record in tasks.items()
                }
                for account_id, tasks in self._records.items()
            },
        )
