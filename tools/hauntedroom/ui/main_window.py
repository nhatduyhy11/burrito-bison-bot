"""Main window: accounts on the left, the selected account's controls on the right."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QDesktopServices,
    QGuiApplication,
    QIcon,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from hauntedroom.core.cli import DEFAULT_PROFILE_DIR
from hauntedroom.paths import PROJECT_ROOT
from hauntedroom.service.accounts import AccountStore, canonical_profile
from hauntedroom.service.manager import LOG_LINES_KEPT, SessionManager
from hauntedroom.service.models import BrowserState, FlowState, SessionState
from hauntedroom.ui.dialogs import AccountDialog, HeroPriorityDialog
from hauntedroom.ui.labels import (
    FLOW_GROUPS,
    RED,
    SERVER_LABELS,
    status_color,
    status_text,
)
from hauntedroom.ui.schedule_tab import ScheduleTab

LOG_FLUSH_MS = 150
ACCOUNT_ROLE = Qt.ItemDataRole.UserRole


class _Bridge(QObject):
    """Turn worker-thread callbacks into signals delivered on the UI thread."""

    state = Signal(str)
    record = Signal(str)
    shutdown_done = Signal(bool)

    def on_state(self, account_id: str, state: SessionState) -> None:
        self.state.emit(account_id)

    def on_record(self, account_id: str) -> None:
        self.record.emit(account_id)


def _dot(color: str) -> QIcon:
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(5, 5, 14, 14)
    painter.end()
    return QIcon(pixmap)


class _Screenshot(QLabel):
    """Shows an image scaled to the available room, keeping its aspect ratio."""

    def __init__(self) -> None:
        super().__init__("Chưa có ảnh chụp")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(220, 240)
        self._original = QPixmap()

    def show_file(self, path: str) -> None:
        self._original = QPixmap(path) if path else QPixmap()
        if self._original.isNull():
            self.setText("Chưa có ảnh chụp")
        else:
            self._scale()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._scale()

    def _scale(self) -> None:
        if not self._original.isNull():
            self.setPixmap(
                self._original.scaled(
                    self.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )


class MainWindow(QMainWindow):
    def __init__(self, store: AccountStore, manager_factory=SessionManager) -> None:
        super().__init__()
        self.setWindowTitle("Haunted Room Bot")
        self.resize(1080, 720)
        self._bridge = _Bridge()
        self.manager = manager_factory(store, self._bridge)
        self._selected: str | None = None
        self._log_position = 0
        self._closing = False
        self._may_close = False

        self._bridge.state.connect(self._on_state)
        self._bridge.record.connect(self._on_record)
        self._bridge.shutdown_done.connect(self._on_shutdown_done)
        self._log_timer = QTimer(self, interval=LOG_FLUSH_MS)
        self._log_timer.timeout.connect(self._flush_log)
        self._log_timer.start()

        splitter = QSplitter()
        splitter.addWidget(self._build_sidebar())
        splitter.addWidget(self._build_detail())
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 820])
        self.setCentralWidget(splitter)
        self._reload_accounts()

    # Construction ------------------------------------------------------------

    def _build_sidebar(self) -> QWidget:
        self.accounts = QListWidget()
        self.accounts.setSpacing(2)
        self.accounts.currentItemChanged.connect(lambda *_: self._select_current())
        self.add_button = QPushButton("Thêm tài khoản")
        self.add_button.clicked.connect(self._add_account)
        self.edit_button = QPushButton("Sửa")
        self.edit_button.clicked.connect(self._edit_account)
        self.remove_button = QPushButton("Xoá")
        self.remove_button.clicked.connect(self._remove_account)
        self.open_all_button = QPushButton("Mở tất cả")
        self.open_all_button.clicked.connect(self.manager.open_all)
        self.stop_all_button = QPushButton("Dừng tất cả")
        self.stop_all_button.setToolTip("Dừng việc đang chạy, giữ trình duyệt mở.")
        self.stop_all_button.clicked.connect(self.manager.stop_all_flows)
        self.close_all_button = QPushButton("Đóng tất cả")
        self.close_all_button.clicked.connect(self.manager.close_all)
        heroes = QPushButton("Ưu tiên tướng…")
        heroes.clicked.connect(lambda: HeroPriorityDialog(self).exec())

        grid = QGridLayout()
        grid.addWidget(self.add_button, 0, 0, 1, 2)
        grid.addWidget(self.edit_button, 1, 0)
        grid.addWidget(self.remove_button, 1, 1)
        grid.addWidget(self.open_all_button, 2, 0)
        grid.addWidget(self.close_all_button, 2, 1)
        grid.addWidget(self.stop_all_button, 3, 0, 1, 2)
        grid.addWidget(heroes, 4, 0, 1, 2)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.addWidget(QLabel("<b>Tài khoản</b>"))
        layout.addWidget(self.accounts, 1)
        layout.addLayout(grid)
        return panel

    def _build_detail(self) -> QWidget:
        self._title = QLabel()
        self._title.setStyleSheet("font-size: 18px; font-weight: 600;")
        self._status = QLabel()
        self.browser_button = QPushButton()
        self.browser_button.setMinimumWidth(150)
        self.browser_button.clicked.connect(self._toggle_browser)
        heading = QVBoxLayout()
        heading.addWidget(self._title)
        heading.addWidget(self._status)
        top = QHBoxLayout()
        top.addLayout(heading, 1)
        top.addWidget(self.browser_button)

        self._error = QLabel()
        self._error.setWordWrap(True)
        self._error.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._error.setStyleSheet(f"color: {RED};")

        self.schedule_tab = ScheduleTab(
            lambda: self.manager.store.records(self._selected) if self._selected else {}
        )
        self.schedule_tab.changed.connect(self._save_schedule)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_control_tab(), "Điều khiển")
        self.tabs.addTab(self.schedule_tab, "Lịch chạy")
        self.tabs.addTab(self._build_log_tab(), "Nhật ký")

        detail = QWidget()
        layout = QVBoxLayout(detail)
        layout.addLayout(top)
        layout.addWidget(self._error)
        layout.addWidget(self.tabs, 1)

        empty = QLabel(
            "Chưa có tài khoản nào.\nBấm “Thêm tài khoản” để tạo profile đầu tiên."
        )
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stack = QStackedWidget()
        self._stack.addWidget(empty)
        self._stack.addWidget(detail)
        return self._stack

    def _build_control_tab(self) -> QWidget:
        self.pause_button = QPushButton("Tạm dừng")
        self.pause_button.clicked.connect(self._toggle_pause)
        self.boss_button = QPushButton("Dừng ở boss kế")
        self.boss_button.clicked.connect(
            lambda: self._worker().pause_at_boss(final_only=False)
        )
        self.final_boss_button = QPushButton("Dừng ở boss cuối")
        self.final_boss_button.clicked.connect(
            lambda: self._worker().pause_at_boss(final_only=True)
        )
        self.stop_button = QPushButton("Dừng")
        self.stop_button.setStyleSheet(
            f"QPushButton:enabled {{ background: {RED}; color: white; font-weight: 600; }}"
        )
        self.stop_button.clicked.connect(lambda: self._worker().stop_flow())
        self.detect_button = QPushButton("Tự nhận màn hình và chạy")
        self.detect_button.setToolTip("Nhìn màn hình game đang mở và chạy việc phù hợp.")
        self.detect_button.clicked.connect(lambda: self._worker().detect_and_start())
        running = QHBoxLayout()
        running.addWidget(self.detect_button)
        running.addStretch(1)
        for button in (
            self.boss_button,
            self.final_boss_button,
            self.pause_button,
            self.stop_button,
        ):
            running.addWidget(button)

        self.flow_buttons: dict[str, QPushButton] = {}
        flows = QWidget()
        flows_layout = QVBoxLayout(flows)
        for title, commands in FLOW_GROUPS:
            group = QGroupBox(title)
            grid = QGridLayout(group)
            for index, (key, label, tooltip) in enumerate(commands):
                button = QPushButton(label)
                button.setToolTip(tooltip)
                button.setMinimumHeight(32)
                button.clicked.connect(
                    lambda _=False, key=key: self._worker().start_flow(key)
                )
                self.flow_buttons[key] = button
                grid.addWidget(button, index // 3, index % 3)
            flows_layout.addWidget(group)
        flows_layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(flows)

        self.capture_button = QPushButton("Chụp màn hình")
        self.capture_button.clicked.connect(lambda: self._worker().capture())
        self.folder_button = QPushButton("Mở thư mục ảnh")
        self.folder_button.clicked.connect(self._open_screenshot_folder)
        self._screenshot = _Screenshot()
        side = QVBoxLayout()
        side.addWidget(self._screenshot, 1)
        side.addWidget(self.capture_button)
        side.addWidget(self.folder_button)

        body = QHBoxLayout()
        body.addWidget(scroll, 5)
        body.addLayout(side, 2)
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addLayout(running)
        layout.addLayout(body, 1)
        return tab

    def _build_log_tab(self) -> QWidget:
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(LOG_LINES_KEPT)
        self.log.setStyleSheet("font-family: Consolas, Menlo, monospace;")
        copy = QPushButton("Sao chép")
        copy.clicked.connect(
            lambda: QGuiApplication.clipboard().setText(self.log.toPlainText())
        )
        clear = QPushButton("Xoá nhật ký")
        clear.clicked.connect(self._clear_log)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(copy)
        row.addWidget(clear)
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(self.log, 1)
        layout.addLayout(row)
        return tab

    # Accounts ----------------------------------------------------------------

    def _worker(self):
        assert self._selected is not None
        return self.manager.worker(self._selected)

    def _reload_accounts(self, select: str | None = None) -> None:
        select = select or self._selected
        self.accounts.blockSignals(True)
        self.accounts.clear()
        for account in self.manager.store.accounts:
            item = QListWidgetItem()
            item.setData(ACCOUNT_ROLE, account.id)
            self.accounts.addItem(item)
            self._render_item(item)
            if account.id == select:
                self.accounts.setCurrentItem(item)
        if self.accounts.currentRow() < 0 and self.accounts.count():
            self.accounts.setCurrentRow(0)
        self.accounts.blockSignals(False)
        self._select_current()

    def _render_item(self, item: QListWidgetItem) -> None:
        account_id = item.data(ACCOUNT_ROLE)
        state = self.manager.state(account_id)
        name = self.manager.store.get(account_id).name
        item.setText(f"{name}\n{status_text(state)}")
        item.setIcon(_dot(status_color(state)))

    def _select_current(self) -> None:
        item = self.accounts.currentItem()
        self._selected = item.data(ACCOUNT_ROLE) if item else None
        self._stack.setCurrentIndex(1 if item else 0)
        self._log_position = 0
        self.log.clear()
        if self._selected is not None:
            account = self.manager.store.get(self._selected)
            self._title.setText(account.name)
            self._flush_log()
            self._scroll_log_to_end()
            self.schedule_tab.show_tasks(account.schedule)
        self._render_state()

    def _add_account(self) -> None:
        # Offer the CLI's logged-in profile once, for whoever used the bot before.
        suggested = ""
        cli_profile = PROJECT_ROOT / DEFAULT_PROFILE_DIR
        used = {canonical_profile(a.profile_dir) for a in self.manager.store.accounts}
        if cli_profile.is_dir() and canonical_profile(cli_profile) not in used:
            suggested = str(cli_profile)
        saved: list[str] = []

        def save(account) -> None:
            self.manager.save_account(account)
            saved.append(account.id)

        if AccountDialog(self, None, save, suggested).exec():
            self._reload_accounts(saved[-1])

    def _edit_account(self) -> None:
        if self._selected is not None:
            account = self.manager.store.get(self._selected)
            if AccountDialog(self, account, self.manager.save_account).exec():
                self._reload_accounts()

    def _remove_account(self) -> None:
        if self._selected is None:
            return
        account = self.manager.store.get(self._selected)
        answer = QMessageBox.question(
            self,
            "Xoá tài khoản",
            f"Xoá “{account.name}” khỏi danh sách?\n\n"
            f"Thư mục profile vẫn được giữ lại:\n{account.profile_dir}",
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self.manager.remove_account(account.id)
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Không xoá được", str(error))
            self._reload_accounts()

    def _save_schedule(self, tasks: tuple) -> None:
        if self._selected is not None:
            self.manager.set_schedule(self._selected, tasks)

    # State -------------------------------------------------------------------

    def _on_state(self, account_id: str) -> None:
        for row in range(self.accounts.count()):
            item = self.accounts.item(row)
            if item.data(ACCOUNT_ROLE) == account_id:
                self._render_item(item)
        if account_id == self._selected:
            self._render_state()

    def _on_record(self, account_id: str) -> None:
        if account_id == self._selected:
            self.schedule_tab.refresh_records()

    def _render_state(self) -> None:
        states = [self.manager.state(a.id) for a in self.manager.store.accounts]
        live = not self._closing
        self.add_button.setEnabled(live)
        self.open_all_button.setEnabled(live and any(s.can_open_browser for s in states))
        self.close_all_button.setEnabled(
            live and any(not s.can_open_browser for s in states)
        )
        self.stop_all_button.setEnabled(live and any(s.can_stop_flow for s in states))
        selected = self._selected
        state = self.manager.state(selected) if selected else SessionState()
        editable = live and selected is not None and state.can_open_browser
        self.edit_button.setEnabled(editable)
        self.remove_button.setEnabled(editable)
        if selected is None:
            return

        server = SERVER_LABELS[self.manager.store.get(selected).server]
        self._status.setText(f"{status_text(state)}  ·  Máy chủ {server}")
        self._status.setStyleSheet(f"color: {status_color(state)};")
        self._error.setText(state.last_error or "")
        self._error.setVisible(bool(state.last_error))
        self.browser_button.setText(
            "Mở trình duyệt" if state.can_open_browser else "Đóng trình duyệt"
        )
        self.browser_button.setEnabled(live and state.browser is not BrowserState.CLOSING)
        for button in (self.detect_button, *self.flow_buttons.values()):
            button.setEnabled(live and state.can_start_flow)
        paused = state.flow is FlowState.PAUSED
        self.pause_button.setText("Tiếp tục" if paused else "Tạm dừng")
        self.pause_button.setEnabled(live and state.can_stop_flow and state.can_pause)
        for button in (self.boss_button, self.final_boss_button):
            button.setEnabled(
                live and state.flow is FlowState.RUNNING and state.can_pause_at_boss
            )
        self.stop_button.setEnabled(live and state.can_stop_flow)
        self.capture_button.setEnabled(live and state.browser is BrowserState.READY)
        self.folder_button.setEnabled(state.last_screenshot is not None)
        self._screenshot.show_file(str(state.last_screenshot or ""))

    def _toggle_browser(self) -> None:
        worker = self._worker()
        if self.manager.state(self._selected or "").can_open_browser:
            worker.start_browser()
        else:
            worker.close_browser()

    def _toggle_pause(self) -> None:
        worker = self._worker()
        if self.manager.state(self._selected or "").flow is FlowState.PAUSED:
            worker.resume()
        else:
            worker.pause()

    def _open_screenshot_folder(self) -> None:
        path = self.manager.state(self._selected or "").last_screenshot
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    # Log ---------------------------------------------------------------------

    def _flush_log(self) -> None:
        if self._selected is None:
            return
        self._log_position, lines = self.manager.log(self._selected).read(
            self._log_position
        )
        if not lines:
            return
        bar = self.log.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 2
        self.log.appendPlainText("\n".join(lines))
        if follow:
            self._scroll_log_to_end()

    def _scroll_log_to_end(self) -> None:
        bar = self.log.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _clear_log(self) -> None:
        self.log.clear()
        if self._selected is not None:
            self.manager.log(self._selected).clear()

    # Shutdown ----------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._may_close:
            event.accept()
            return
        event.ignore()
        if self._closing:
            return
        self._closing = True
        self.setWindowTitle("Haunted Room Bot: đang đóng trình duyệt…")
        self._render_state()
        # Browsers need a moment to save their profile; keep the window responsive.
        threading.Thread(
            target=lambda: self._bridge.shutdown_done.emit(self.manager.shutdown()),
            daemon=True,
        ).start()

    def _on_shutdown_done(self, _clean: bool) -> None:
        self._may_close = True
        self.close()
