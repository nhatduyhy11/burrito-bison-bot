# TowerGame — runtime state (bbb-7ba)

Chạy từ thư mục gốc repo, dùng `uv` và Google Chrome:

```sh
uv run python mini-script/tower-runtime/tower_runtime.py --games 1 --profile .tmp/p535
```

Đóng Chrome đang dùng cùng profile trước khi chạy. Đăng nhập nếu cần. Bot đọc cây UI
để mở Kết Nối Ước Mơ → Xây Nhà Mơ Ước → bắt đầu. Nếu skin/đường vào event đổi,
mở màn Xây Nhà Mơ Ước bằng tay trong cửa sổ đó; bot tiếp tục khi thấy `btn_start`.

Bot không dùng ảnh hoặc OpenCV. Mỗi block, bot đọc góc, dây, tọa độ, đồng hồ page,
FPS, `blockOffsetX` và tổng vị trí thả từ `blockDropXStore`. Nó giải lần giao tiếp theo
với mục tiêu kéo tổng lệch về 0, giới hạn mục tiêu trong vùng đáp an toàn, và dự đoán
vị trí line lúc chạm bằng tổng trôi từng frame. Không cần một vòng lắc để lấy mẫu.

Chỉ thao tác bằng `page.mouse.click`. Không cài hook/override, gọi hàm chơi game,
sửa điểm/state hoặc tự gửi packet. Điểm là số tầng thật do client gửi khi thua.
Để ván kết thúc bình thường trước khi đóng trình duyệt.

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--profile PATH` | bắt buộc | Profile đăng nhập |
| `--games N` | 1 | Số ván, chờ kết quả rồi mới bắt đầu ván tiếp |
| `--latency MS` | 0 | Độ sớm ban đầu; tự hiệu chỉnh theo vị trí thả thật |
| `--timeout SEC` | 180 | Thời gian chờ tìm màn bắt đầu |
| `--cdp-port PORT` | 0 (tắt) | Cổng debug Chrome, chỉ dùng khi cần kiểm tra |

Log `.tmp/minigame/tower-runtime-<profile>-<time>/state.jsonl` gồm state khi sẵn sàng,
thời điểm/vị trí thả dự kiến, lần click, vị trí đáp thật và kết quả. Không capture
socket hay thông tin đăng nhập. Khi state/FPS sai hoặc không tìm được điểm thả an toàn,
bot báo lỗi; khi không có tiến triển trong 15 giây, bot dừng.

Mô hình swing có thể giải tới dưới ms, nhưng click thật vẫn bị lượng tử theo frame
và chịu jitter của trình duyệt. Trôi dự đoán giả định FPS giữ gần mức vừa đọc; bot
đọc lại sát thời điểm thả và dùng tổng lệch thật để sửa sai ở tầng kế tiếp. Đây là
chính sách cân bằng tháp theo từng tầng, chưa chứng minh tối ưu toàn ván.

Kiểm thử bộ giải:

```sh
uv run python -m unittest tests.test_tower_runtime
```
