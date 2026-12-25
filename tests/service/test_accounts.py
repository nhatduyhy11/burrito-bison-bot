import tempfile
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest import TestCase

from hauntedroom.core.cli import CN_URL
from hauntedroom.service.accounts import Account, AccountStore, canonical_profile
from hauntedroom.service.schedule import ScheduleTask, TaskRecord


class AccountStoreTest(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)

    def account(self, name="a", /, **changes):
        fields = {"id": name, "name": name, "profile_dir": str(self.dir / name)}
        return Account(**{**fields, **changes})

    def test_round_trip_with_schedule_and_history(self):
        account = self.account(
            server="cn",
            schedule=(
                ScheduleTask("a", "claim_mail", at="07:30"),
                ScheduleTask("b", "claim_afk", every_minutes=120, enabled=False),
            ),
        )
        record = TaskRecord(datetime(2026, 1, 2, 3, 4), False, 1, datetime(2026, 1, 2))
        store = AccountStore(self.dir)
        store.save(account)
        store.set_record(account.id, "a", record)
        loaded = AccountStore(self.dir)
        self.assertEqual(loaded.accounts, (account,))
        self.assertEqual(loaded.records(account.id), {"a": record})
        self.assertEqual(loaded.accounts[0].url, CN_URL)

    def test_two_accounts_cannot_share_a_profile(self):
        store = AccountStore(self.dir)
        first = self.account("a", name="Tài khoản chính")
        store.save(first)
        same = str(self.dir / "x" / ".." / "a")
        self.assertEqual(
            canonical_profile(same), canonical_profile(first.profile_dir)
        )
        with self.assertRaisesRegex(ValueError, "same profile"):
            store.save(self.account("b", profile_dir=same))
        self.assertEqual(AccountStore(self.dir).accounts, (first,))

    def test_remove_forgets_history_but_keeps_the_profile_folder(self):
        store = AccountStore(self.dir)
        account = self.account("a")
        (self.dir / "a").mkdir()
        store.save(account)
        store.set_record(account.id, "t", TaskRecord())
        store.remove(account.id)
        self.assertEqual(AccountStore(self.dir).accounts, ())
        self.assertEqual(AccountStore(self.dir).records(account.id), {})
        self.assertTrue((self.dir / "a").is_dir())

    def test_damaged_account_file_is_reported_not_replaced(self):
        path = self.dir / "accounts.json"
        for text in (
            "{",
            "[]",
            '{"version": 9, "accounts": []}',
            '{"version": 1, "accounts": [{"id": "a"}]}',
        ):
            path.write_text(text, encoding="utf-8")
            with self.subTest(text=text), self.assertRaises(ValueError):
                AccountStore(self.dir)
            self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_damaged_history_is_ignored(self):
        (self.dir / "schedule_state.json").write_text("[]", encoding="utf-8")
        with redirect_stdout(StringIO()):
            self.assertEqual(AccountStore(self.dir).records("a"), {})

    def test_rejects_invalid_accounts(self):
        for changes in (
            {"id": "../x"},
            {"name": " "},
            {"profile_dir": ""},
            {"browser": "firefox"},
            {"server": "eu"},
            {"server": "custom", "custom_url": "file:///c:/x"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Account(**{"id": "a", "name": "a", "profile_dir": "a", **changes})
