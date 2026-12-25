"""Account editor and hero priority editor."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hauntedroom.flows.automap_support.vision.hero_levelup import (
    HERO_ASCEND_TEMPLATE_NAME,
    HERO_LEVELUP_TEMPLATE_PATHS,
)
from hauntedroom.hero_priority import (
    HeroPriorityConfig,
    load_default_hero_priority,
    load_hero_priority,
    reset_hero_priority,
    save_hero_priority,
)
from hauntedroom.service.accounts import (
    BROWSERS,
    CUSTOM_SERVER,
    Account,
    default_profile_dir,
    new_id,
)
from hauntedroom.ui.labels import BROWSER_NAMES, HERO_LABELS, RED, SERVER_LABELS


def _button_box(dialog: QDialog, accept) -> QDialogButtonBox:
    box = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
    )
    box.button(QDialogButtonBox.StandardButton.Save).setText("Lưu")
    box.button(QDialogButtonBox.StandardButton.Cancel).setText("Huỷ")
    box.accepted.connect(accept)
    box.rejected.connect(dialog.reject)
    return box


class AccountDialog(QDialog):
    """Create or edit an account; ``save`` raises ValueError to keep it open."""

    def __init__(
        self,
        parent: QWidget | None,
        account: Account | None,
        save,
        suggested_profile: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sửa tài khoản" if account else "Thêm tài khoản")
        self.setMinimumWidth(520)
        self._save = save
        self._original = account
        self._id = account.id if account else new_id()
        profile = account.profile_dir if account else suggested_profile
        self._name = QLineEdit(account.name if account else "")
        self._name.setPlaceholderText("Ví dụ: Tài khoản chính")
        self._server = QComboBox()
        for key, label in SERVER_LABELS.items():
            self._server.addItem(label, key)
        self._url = QLineEdit(account.custom_url if account else "")
        self._url.setPlaceholderText("https://…")
        self._browser = QComboBox()
        for key in BROWSERS:
            self._browser.addItem(BROWSER_NAMES[key], key)
        if account:
            self._server.setCurrentIndex(self._server.findData(account.server))
            self._browser.setCurrentIndex(self._browser.findData(account.browser))
        self._profile = QLineEdit(profile or default_profile_dir(self._id))
        browse = QPushButton("Chọn…")
        browse.clicked.connect(self._choose_profile)
        profile_row = QHBoxLayout()
        profile_row.addWidget(self._profile, 1)
        profile_row.addWidget(browse)

        note = QLabel(
            "Thư mục profile giữ phiên đăng nhập của tài khoản. Lần đầu mở, hãy tự "
            "đăng nhập trong cửa sổ trình duyệt; app không đọc hay lưu mật khẩu."
        )
        note.setWordWrap(True)
        self._error = QLabel()
        self._error.setWordWrap(True)
        self._error.setStyleSheet(f"color: {RED};")
        self._error.hide()

        form = QFormLayout()
        form.addRow("Tên", self._name)
        form.addRow("Máy chủ", self._server)
        form.addRow("Địa chỉ game", self._url)
        form.addRow("Trình duyệt", self._browser)
        form.addRow("Thư mục profile", profile_row)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(self._error)
        layout.addWidget(_button_box(self, self._accept))
        self._server.currentIndexChanged.connect(self._update_url)
        self._update_url()

    def _update_url(self) -> None:
        self._url.setEnabled(self._server.currentData() == CUSTOM_SERVER)

    def _choose_profile(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Chọn thư mục profile", self._profile.text()
        )
        if folder:
            self._profile.setText(folder)

    def _accept(self) -> None:
        if not self._name.text().strip():
            self._show_error("Hãy nhập tên tài khoản.")
            return
        try:
            self._save(
                Account(
                    id=self._id,
                    name=self._name.text().strip(),
                    profile_dir=self._profile.text().strip(),
                    server=self._server.currentData(),
                    custom_url=self._url.text().strip(),
                    browser=self._browser.currentData(),
                    schedule=self._original.schedule if self._original else (),
                )
            )
        except (OSError, ValueError) as error:
            self._show_error(f"Không lưu được: {error}")
            return
        self.accept()

    def _show_error(self, text: str) -> None:
        self._error.setText(text)
        self._error.show()


class HeroPriorityDialog(QDialog):
    """Drag hero cards between lists; saved order applies from the next picker."""

    def __init__(self, parent: QWidget | None = None, path: Path | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ưu tiên chọn tướng")
        self.resize(780, 520)
        self._path = path
        self._assets = {
            item.name: item
            for item in HERO_LEVELUP_TEMPLATE_PATHS
            if item.name != HERO_ASCEND_TEMPLATE_NAME
        }
        self._config = load_hero_priority(path)
        self._priority = self._list()
        self._ignored = self._list()
        self._disabled = self._list()

        columns = QHBoxLayout()
        for title, hint, widget, stretch in (
            ("Ưu tiên", "Trên cùng được chọn trước.", self._priority, 3),
            ("Né", "Chỉ chọn khi không còn thẻ khác.", self._ignored, 2),
            ("Không tìm", "Coi như thẻ lạ.", self._disabled, 2),
        ):
            column = QVBoxLayout()
            column.addWidget(QLabel(f"<b>{title}</b><br><small>{hint}</small>"))
            column.addWidget(widget)
            columns.addLayout(column, stretch)

        reset = QPushButton("Về mặc định")
        reset.clicked.connect(self._reset)
        buttons = QHBoxLayout()
        buttons.addWidget(reset)
        buttons.addWidget(_button_box(self, self._accept), 1)
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel("Kéo thả để đổi thứ tự hoặc chuyển cột. Thẻ Thần Khí luôn được chọn đầu tiên.")
        )
        layout.addLayout(columns)
        layout.addLayout(buttons)
        self._fill(self._config)

    def _list(self) -> QListWidget:
        widget = QListWidget()
        widget.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        widget.setDefaultDropAction(Qt.DropAction.MoveAction)
        widget.setIconSize(QSize(96, 32))
        return widget

    def _fill(self, config: HeroPriorityConfig) -> None:
        self._config = config
        unlisted = sorted(
            set(self._assets) - {*config.priority, *config.ignored, *config.disabled}
        )
        for widget, names in (
            (self._priority, (*config.priority, *unlisted)),
            (self._ignored, config.ignored),
            (self._disabled, config.disabled),
        ):
            widget.clear()
            for name in names:
                item = QListWidgetItem(HERO_LABELS.get(name, Path(name).stem))
                if name in self._assets:
                    item.setIcon(QIcon(QPixmap(str(self._assets[name]))))
                item.setData(Qt.ItemDataRole.UserRole, name)
                widget.addItem(item)

    @staticmethod
    def _names(widget: QListWidget) -> tuple[str, ...]:
        return tuple(
            widget.item(row).data(Qt.ItemDataRole.UserRole)
            for row in range(widget.count())
        )

    def config(self) -> HeroPriorityConfig:
        return replace(
            self._config,
            priority=self._names(self._priority),
            ignored=self._names(self._ignored),
            disabled=self._names(self._disabled),
        )

    def _reset(self) -> None:
        self._fill(load_default_hero_priority())

    def _accept(self) -> None:
        config = self.config()
        if config == load_default_hero_priority():
            reset_hero_priority(self._path)
        else:
            save_hero_priority(config, self._path)
        self.accept()
