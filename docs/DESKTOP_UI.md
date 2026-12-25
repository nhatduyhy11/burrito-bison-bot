# Desktop UI

App PySide6 điều khiển bot bằng nút bấm, cho một hoặc nhiều tài khoản. App dùng
chung flow, browser bootstrap và OpenCV với CLI; không cài hay lắng nghe hotkey.

```shell
uv run --group ui python tools/hauntedroom_ui.py
```

## Bắt đầu

1. **Thêm tài khoản**. Nếu máy đã có profile của CLI (`.tmp/hauntedroom-profile`),
   app gợi ý dùng lại profile đó. Muốn dùng profile khác đã đăng nhập thì chọn thư
   mục của nó.
2. **Mở trình duyệt**, tự đăng nhập trong cửa sổ Chrome ở lần đầu. App không đọc
   hay lưu mật khẩu.
3. Chọn việc cần chạy, hoặc bấm **Tự nhận màn hình và chạy** (giống `Shift+1`).

Không mở CLI và app trên cùng một profile cùng lúc: Chrome khóa profile, bên mở
sau sẽ báo lỗi. Mỗi tài khoản phải có thư mục profile riêng.

Profile trống không ở lại màn đăng nhập: game có thể tự tạo tài khoản khách và
vào thẳng màn tạo nhân vật.

## Lịch chạy

| Việc | Khi rảnh ở sảnh | Khi đang cày map liên tục |
| --- | --- | --- |
| Nhận thư, nhận AFK | Chạy ngay khi đến giờ | Chạy giữa hai map |
| Cày map liên tục | Bắt đầu, chạy tới khi bấm Dừng | Bỏ qua, chờ tới khi rảnh |

- Hằng ngày: mỗi ngày một lần. Mở app sau giờ đã đặt thì việc của hôm nay chạy
  ngay; ngày không mở app thì không chạy bù.
- Lặp lại: tính từ lần chạy gần nhất.
- Lỗi thì thử lại sau 10 phút, tối đa 3 lần mỗi lượt.
- Chưa đăng nhập, đang ở trong trận hoặc màn tạo nhân vật thì lịch chờ, không tính
  là lỗi.
- App phải đang chạy và trình duyệt của tài khoản phải đang mở.

## Nhận thư và AFK

Hai flow này không match ảnh. `game_ui.js` đọc cây giao diện Cocos đang mở để lấy
vị trí nút, rồi bot click chuột bình thường. Script chỉ đọc: không gọi handler,
không gửi packet.

- Không bấm **Xóa thư đã đọc**, càn quét nhanh (tốn thể lực) hay nút mua.
- Popup che sảnh được đóng bằng nút đóng của nó. Popup không có nút đóng thì flow
  dừng, báo lỗi và lưu ảnh; bot không đoán chỗ bấm.
- Đang có trận, minigame hoặc cốt truyện thì flow không bấm gì.

Nếu game đổi tên node, sửa các hằng số ở đầu `flows/lobby_rewards.py`.

## Ưu tiên tướng

Nút **Ưu tiên tướng…** sửa `user_data/hero_priority.json`, áp dụng cho mọi tài
khoản và cả CLI từ lần chọn tướng kế tiếp. Xem
[README của asset](../tools/rooms/automap/hero_levelup/README.md).

## Dữ liệu

Tất cả nằm trong `user_data/` (Git ignore; đổi chỗ bằng biến môi trường
`HAUNTEDROOM_USER_DATA`):

| Đường dẫn | Nội dung |
| --- | --- |
| `accounts.json` | Tên, máy chủ, thư mục profile, lịch |
| `schedule_state.json` | Lần chạy gần nhất của từng lịch |
| `hero_priority.json` | Ưu tiên tướng đã chỉnh; không có thì dùng mặc định |
| `profiles/<id>/` | Profile Chrome, **chứa phiên đăng nhập**: không chia sẻ |
| `screenshots/` | Ảnh chụp từ app |

Xóa tài khoản trong app không xóa thư mục profile.

## Kiến trúc

```text
hauntedroom_runner.py (CLI, hotkey)      hauntedroom_ui.py (PySide6)
            |                                      |
     runner/standby.py                      SessionManager
            |                                      |  mỗi tài khoản:
            |                              SessionWorker (1 thread + 1 asyncio loop)
            |                                      |
            |                                 BotService
            +----------- service/browser.py -------+
                       runner/commands.py
```

- `service/` không import Qt; chỉ `ui/` được import Qt.
- Mỗi tài khoản một thread thay cho `qasync` trong kế hoạch cũ: OpenCV chạy đồng
  bộ nên một loop chung sẽ làm đứng UI và các tài khoản khác.
- UI render từ `SessionState`, không suy trạng thái từ log. `print()` của flow
  được tách theo tài khoản bằng `ContextVar` và vẫn in ra console.
- Tăng tốc trận, ads-free và ghi đè điểm minigame không có trong app.

## Chưa có

- Đóng gói `.exe`.
- YGG2 (vẫn chạy qua CLI `--ygg2`).
- Dev reload; dùng CLI `--dev-reload`.
