"""Edit one account's schedule."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QTime, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from hauntedroom.service.accounts import new_id
from hauntedroom.service.schedule import (
    MAX_INTERVAL_MINUTES,
    MIN_INTERVAL_MINUTES,
    SCHEDULABLE_COMMANDS,
    ScheduleTask,
    TaskRecord,
)
from hauntedroom.ui.labels import COMMAND_LABELS

COLUMNS = ("Bật", "Việc", "Khi nào", "Lần gần nhất", "")


def when_text(task: ScheduleTask) -> str:
    if task.at is not None:
        return f"Hằng ngày lúc {task.at}"
    return f"Mỗi {task.every_minutes} phút"


def record_text(record: TaskRecord | None) -> str:
    if record is None or (record.last_done is None and record.last_failure is None):
        return "Chưa chạy"
    if record.failures and record.last_failure is not None:
        return f"{record.last_failure:%d/%m %H:%M}: lỗi, sẽ thử lại"
    result = "xong" if record.last_ok else "lỗi, bỏ qua lượt này"
    return f"{record.last_done:%d/%m %H:%M}: {result}"


class ScheduleTab(QWidget):
    changed = Signal(tuple)

    def __init__(self, records: Callable[[], dict[str, TaskRecord]]) -> None:
        super().__init__()
        self._records = records
        self._tasks: tuple[ScheduleTask, ...] = ()

        self._command = QComboBox()
        for key in SCHEDULABLE_COMMANDS:
            self._command.addItem(COMMAND_LABELS[key], key)
        self._mode = QComboBox()
        self._mode.addItems(["Hằng ngày lúc", "Lặp lại mỗi"])
        self._time = QTimeEdit(QTime(8, 0))
        self._time.setDisplayFormat("HH:mm")
        self._minutes = QSpinBox()
        self._minutes.setRange(MIN_INTERVAL_MINUTES, MAX_INTERVAL_MINUTES)
        self._minutes.setValue(240)
        self._minutes.setSuffix(" phút")
        self._mode.currentIndexChanged.connect(self._update_mode)
        add = QPushButton("Thêm")
        add.clicked.connect(self._add)
        self._suggest = QPushButton("Thêm lịch gợi ý")
        self._suggest.clicked.connect(self._add_defaults)

        row = QHBoxLayout()
        for widget in (self._command, self._mode, self._time, self._minutes, add):
            row.addWidget(widget)
        row.addStretch(1)
        row.addWidget(self._suggest)

        self._table = QTableWidget(0, len(COLUMNS))
        self._table.setHorizontalHeaderLabels(COLUMNS)
        self._table.verticalHeader().hide()
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        note = QLabel(
            "Lịch chỉ chạy khi trình duyệt của tài khoản đang mở và game ở sảnh. "
            "Lúc đang cày map liên tục, việc nhận quà được làm giữa hai map. "
            "Lỗi thì thử lại sau 10 phút, tối đa 3 lần."
        )
        note.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(self._table, 1)
        layout.addWidget(note)
        self._update_mode()

    def show_tasks(self, tasks: tuple[ScheduleTask, ...]) -> None:
        self._tasks = tasks
        records = self._records()
        self._suggest.setVisible(not tasks)
        self._table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            enabled = QCheckBox()
            enabled.setChecked(task.enabled)
            enabled.toggled.connect(
                lambda on, task_id=task.id: self._set_enabled(task_id, on)
            )
            self._table.setCellWidget(row, 0, enabled)
            for column, text in (
                (1, COMMAND_LABELS[task.command]),
                (2, when_text(task)),
                (3, record_text(records.get(task.id))),
            ):
                self._table.setItem(row, column, QTableWidgetItem(text))
            remove = QPushButton("Xoá")
            remove.clicked.connect(lambda _=False, task_id=task.id: self._remove(task_id))
            self._table.setCellWidget(row, 4, remove)

    def refresh_records(self) -> None:
        records = self._records()
        for row, task in enumerate(self._tasks):
            text = record_text(records.get(task.id))
            self._table.setItem(row, 3, QTableWidgetItem(text))

    def _update_mode(self) -> None:
        daily = self._mode.currentIndex() == 0
        self._time.setVisible(daily)
        self._minutes.setVisible(not daily)

    def _apply(self, tasks: tuple[ScheduleTask, ...]) -> None:
        self.show_tasks(tasks)
        self.changed.emit(tasks)

    def _add(self) -> None:
        daily = self._mode.currentIndex() == 0
        task = ScheduleTask(
            id=new_id(),
            command=self._command.currentData(),
            at=self._time.time().toString("HH:mm") if daily else None,
            every_minutes=None if daily else self._minutes.value(),
        )
        self._apply((*self._tasks, task))

    def _add_defaults(self) -> None:
        self._apply(
            (
                ScheduleTask(id=new_id(), command="lobby_rewards", at="08:00"),
                ScheduleTask(id=new_id(), command="claim_afk", every_minutes=240),
            )
        )

    def _set_enabled(self, task_id: str, enabled: bool) -> None:
        self._tasks = tuple(
            replace(task, enabled=enabled) if task.id == task_id else task
            for task in self._tasks
        )
        self.changed.emit(self._tasks)

    def _remove(self, task_id: str) -> None:
        self._apply(tuple(task for task in self._tasks if task.id != task_id))
