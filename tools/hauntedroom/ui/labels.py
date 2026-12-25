"""Vietnamese labels for commands and states."""
from __future__ import annotations

from hauntedroom.service.models import BrowserState, FlowState, SessionState

# (group title, ((command key, button label, tooltip), ...))
FLOW_GROUPS = (
    (
        "Cày map",
        (
            ("start_auto", "Cày map liên tục", "Từ sảnh: vào map, tự đánh, lặp lại."),
            ("automap", "Đánh trận hiện tại", "Tự đánh map đang mở rồi dừng."),
            ("new_account", "Tài khoản mới", "Qua hướng dẫn đầu game rồi tự đánh."),
        ),
    ),
    (
        "Nhận quà ở sảnh",
        (
            ("lobby_rewards", "Nhận thư + AFK", "Nhận hết thư, rồi nhận rương AFK."),
            ("claim_mail", "Chỉ nhận thư", "Bấm nhận nhanh trong Hộp Thư."),
            ("claim_afk", "Chỉ nhận AFK", "Nhận rương AFK, không dùng càn quét nhanh."),
        ),
    ),
    (
        "Luyện tập",
        (
            ("train", "Luyện tập rồi đánh", "Chọn tướng luyện tập rồi tự đánh."),
            ("train_ad_exit", "Luyện tập, thoát sau QC", "Lặp vào luyện tập rồi thoát."),
            ("train_exit_immediately", "Vào rồi thoát ngay", "Lặp vào luyện tập, thoát ngay."),
        ),
    ),
    (
        "Tướng và nâng cấp",
        (
            ("exp_available", "Nhận EXP tướng", "Mở màn EXP tướng trước khi chạy."),
            ("hero_up_available", "Đột phá tướng", "Mở màn đột phá trước khi chạy."),
            ("research", "Nghiên cứu", "Mở màn Nghiên cứu trước khi chạy."),
            ("artifact", "Thần khí", "Mở màn Thần khí trước khi chạy."),
        ),
    ),
    (
        "Khác",
        (
            ("diamond_collection", "Thu kim cương", "Mở màn thu kim cương trước khi chạy."),
            ("spawn_exit_lvup", "Vào / thoát lên cấp", "Lặp vào phòng, bắt đầu, thoát."),
            ("json_actions", "Macro JSON", "Chạy lặp tools/json_macro/macro.env.json."),
        ),
    ),
)

COMMAND_LABELS = {
    key: label for _, commands in FLOW_GROUPS for key, label, _ in commands
}

HERO_LABELS = {
    "mage_king.png": "Vua Pháp Sư",
    "mage_king_upgrade.png": "Vua Pháp Sư (tăng sao)",
    "dark_lubu.png": "Hắc Lữ Bố",
    "hanuman.png": "Hanuman",
    "soul_spear.png": "Cây Giáo Hút Hồn",
    "thunder_trident.png": "Đinh Ba Sấm Sét",
    "pinocchio.png": "Pinocchio",
    "prayer_box.png": "Hộp Cầu Nguyện",
    "death.png": "Tử Thần (tăng sao)",
    "underworld.png": "U Minh Thần",
    "soul_reaper.png": "Liềm Đoạt Hồn",
}

BROWSER_LABELS = {
    BrowserState.CLOSED: "Đang đóng",
    BrowserState.STARTING: "Đang mở trình duyệt…",
    BrowserState.READY: "Sẵn sàng",
    BrowserState.CLOSING: "Đang đóng trình duyệt…",
    BrowserState.FAILED: "Lỗi trình duyệt",
}

SERVER_LABELS = {"vn": "Việt Nam", "cn": "Trung Quốc", "custom": "Địa chỉ khác"}
BROWSER_NAMES = {"chrome": "Google Chrome", "msedge": "Microsoft Edge", "chromium": "Chromium (Playwright)"}

GREEN, AMBER, RED, GREY, BLUE = "#2e9e5b", "#d08700", "#d1453b", "#8a8f98", "#2f7de1"


def status_text(state: SessionState) -> str:
    if state.browser is not BrowserState.READY or state.flow is FlowState.IDLE:
        return BROWSER_LABELS[state.browser]
    name = COMMAND_LABELS.get(state.command or "", state.command or "")
    return {
        FlowState.PAUSED: f"Tạm dừng: {name}",
        FlowState.STOPPING: f"Đang dừng: {name}",
    }.get(state.flow, f"Đang chạy: {name}")


def status_color(state: SessionState) -> str:
    if state.browser is BrowserState.FAILED:
        return RED
    if state.browser is not BrowserState.READY:
        return GREY if state.browser is BrowserState.CLOSED else AMBER
    if state.flow is FlowState.IDLE:
        return BLUE
    return GREEN if state.flow is FlowState.RUNNING else AMBER
