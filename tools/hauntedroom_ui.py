"""Desktop UI entrypoint: ``uv run --group ui python tools/hauntedroom_ui.py``."""
import os
import sys
import traceback

from hauntedroom.paths import PROJECT_ROOT, USER_DATA_DIR
from hauntedroom.service.accounts import AccountStore
from hauntedroom.service.log_router import install_log_router

try:
    from PySide6.QtCore import QLockFile
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication, QMessageBox
except ModuleNotFoundError:
    raise SystemExit(
        "PySide6 is missing. Run: uv run --group ui python tools/hauntedroom_ui.py"
    ) from None

from hauntedroom.ui.labels import BLUE
from hauntedroom.ui.main_window import MainWindow


def main() -> int:
    # Flows save screenshots and read macros relative to the repository root.
    os.chdir(PROJECT_ROOT)
    install_log_router()
    app = QApplication(sys.argv)
    app.setApplicationName("Haunted Room Bot")
    app.setStyle("Fusion")
    # A red system accent would make selections look like errors.
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Highlight, QColor(BLUE))
    app.setPalette(palette)

    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(USER_DATA_DIR / "app.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, "Haunted Room Bot", "App đang chạy rồi.")
        return 1
    try:
        store = AccountStore()
    except (OSError, ValueError) as error:
        QMessageBox.critical(
            None,
            "Không đọc được danh sách tài khoản",
            f"{error}\n\nHãy sửa hoặc đổi tên file này rồi mở lại app.",
        )
        return 1

    window = MainWindow(store)

    def show_error(kind, error, trace) -> None:
        traceback.print_exception(kind, error, trace)
        QMessageBox.warning(window, "Có lỗi", f"{kind.__name__}: {error}")

    sys.excepthook = show_error
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
