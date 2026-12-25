"""Desktop UI smoke tests on Qt's offscreen platform with a fake browser."""
import os
import sys
import tempfile
import time
from importlib.util import find_spec
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from hauntedroom.hero_priority import load_default_hero_priority, load_hero_priority
from hauntedroom.runner.default_commands import FLOW_DEFINITIONS
from hauntedroom.service import worker as worker_module
from hauntedroom.service.accounts import Account, AccountStore
from hauntedroom.service.log_router import _RoutedStream
from hauntedroom.service.manager import SessionManager
from hauntedroom.service.models import BrowserState, FlowState
from hauntedroom.service.schedule import ScheduleTask

from tests.service.test_manager import Harness

HAS_QT = find_spec("PySide6") is not None
if HAS_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from hauntedroom.ui.dialogs import AccountDialog, HeroPriorityDialog
    from hauntedroom.ui.labels import COMMAND_LABELS, HERO_LABELS
    from hauntedroom.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication


@skipUnless(HAS_QT, "PySide6 is installed with the ui dependency group")
class DesktopUITest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        poll = patch.object(worker_module, "SCHEDULE_POLL_SECONDS", 0.02)
        poll.start()
        self.addCleanup(poll.stop)
        stdout = patch("sys.stdout", _RoutedStream(sys.stdout))
        stdout.start()
        self.addCleanup(stdout.stop)
        self.harness = Harness()
        self.store = AccountStore(self.dir)

    def window(self, *names):
        for name in names:
            self.store.save(Account(name, f"Acc {name}", str(self.dir / name)))
        window = MainWindow(
            self.store,
            lambda store, listener: SessionManager(store, listener, self.harness.worker),
        )
        self.addCleanup(window.manager.shutdown)
        window.show()
        return window

    def until(self, condition):
        deadline = time.monotonic() + 5
        while not condition():
            if time.monotonic() > deadline:
                self.fail("condition not reached")
            self.app.processEvents()
            time.sleep(0.005)

    def test_every_flow_button_has_a_command(self):
        self.assertEqual(set(COMMAND_LABELS), set(FLOW_DEFINITIONS))
        config = load_default_hero_priority()
        self.assertEqual(set(HERO_LABELS), {*config.priority, *config.ignored})

    def test_buttons_follow_the_session_state(self):
        window = self.window("a", "b")
        farm = window.flow_buttons["start_auto"]
        self.assertFalse(farm.isEnabled() or window.stop_button.isEnabled())
        window.browser_button.click()
        self.until(farm.isEnabled)
        self.assertFalse(window.edit_button.isEnabled())
        farm.click()
        self.until(window.stop_button.isEnabled)
        self.assertFalse(farm.isEnabled())
        window.pause_button.click()
        self.until(lambda: window.pause_button.text() == "Tiếp tục")
        window.pause_button.click()
        self.until(lambda: window.pause_button.text() == "Tạm dừng")
        # The other account is unaffected and shows its own state.
        window.accounts.setCurrentRow(1)
        self.assertEqual(window.browser_button.text(), "Mở trình duyệt")
        self.assertFalse(window.stop_button.isEnabled())
        window.accounts.setCurrentRow(0)
        window.stop_button.click()
        self.until(farm.isEnabled)
        self.until(lambda: "start_auto: finished." in window.log.toPlainText())

    def test_closing_the_window_closes_browsers_first(self):
        window = self.window("a")
        window.browser_button.click()
        self.until(window.flow_buttons["start_auto"].isEnabled)
        window.flow_buttons["start_auto"].click()
        self.until(window.stop_button.isEnabled)
        window.close()
        self.assertTrue(window.isVisible())
        self.until(lambda: not window.isVisible())
        state = window.manager.state("a")
        self.assertEqual((state.browser, state.flow), (BrowserState.CLOSED, FlowState.IDLE))

    def test_schedule_edits_are_saved(self):
        window = self.window("a")
        window.schedule_tab._add()
        window.schedule_tab._set_enabled(self.store.get("a").schedule[0].id, False)
        self.assertEqual(
            [(t.command, t.at, t.enabled) for t in AccountStore(self.dir).get("a").schedule],
            [("claim_mail", "08:00", False)],
        )
        window.schedule_tab._remove(self.store.get("a").schedule[0].id)
        self.assertEqual(self.store.get("a").schedule, ())

    def test_account_dialog_keeps_schedule_and_reports_duplicates(self):
        window = self.window("a", "b")
        self.store.set_schedule("a", (ScheduleTask("t", "claim_mail", at="08:00"),))
        dialog = AccountDialog(window, self.store.get("a"), window.manager.save_account)
        dialog._name.setText("Tên mới")
        dialog._profile.setText(str(self.dir / "b"))
        dialog._accept()
        self.assertFalse(dialog._error.isHidden())
        dialog._profile.setText(str(self.dir / "a"))
        dialog._accept()
        saved = self.store.get("a")
        self.assertEqual((saved.name, len(saved.schedule)), ("Tên mới", 1))

    def test_hero_dialog_saves_order_and_reset_removes_the_override(self):
        path = self.dir / "hero_priority.json"
        dialog = HeroPriorityDialog(None, path)
        self.assertEqual(dialog.config(), load_default_hero_priority())
        moved = dialog._priority.takeItem(0)
        dialog._disabled.addItem(moved)
        dialog._accept()
        self.assertEqual(load_hero_priority(path).disabled, ("mage_king.png",))
        dialog = HeroPriorityDialog(None, path)
        dialog._reset()
        dialog._accept()
        self.assertFalse(path.exists())
