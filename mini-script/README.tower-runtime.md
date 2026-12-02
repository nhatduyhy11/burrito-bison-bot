# TowerGame — runtime state (bbb-7ba)

Chạy từ thư mục gốc repo, dùng `uv` và Google Chrome:

```sh
uv run python mini-script/tower-runtime/tower_runtime.py --profile .tmp/p535
```

Đóng Chrome đang dùng cùng profile trước khi chạy. **Bạn tự mở event, bấm bắt đầu
và đóng popup kết quả.** Bot không click các nút này; nó chờ đến khi runtime báo ván
đã bắt đầu rồi tự tiếp quản việc thả block. Mặc định bot tiếp tục chờ ván tiếp theo
cho đến khi bạn đóng cửa sổ Chrome. Có thể bật bot lúc ván đã bắt đầu.

Bot không dùng ảnh hoặc OpenCV. Mỗi block, bot đọc góc, dây, tọa độ, đồng hồ page,
FPS, `blockOffsetX` và tổng vị trí thả từ `blockDropXStore`. Nó tìm **cửa sổ thả an
toàn sớm nhất**, gồm cả thả ngay nếu lúc móc vừa sẵn sàng đã đủ tốt. Cửa sổ cho phép
sai lệch ±0.08w quanh mục tiêu bù tổng lệch; vẫn kiểm tra vùng đáp và giới hạn biên
của toàn bộ dao động tháp sau khi đáp, dựa trên FPS hiện tại.

Bản đầu chờ đúng nghiệm bù lệch = 0 nên có thể bỏ qua một lần thả đủ tốt ngay sau
nghiệm và chờ thêm gần nửa chu kỳ. Bản mới không đợi đúng một điểm đó. Vẫn phải
chờ hoạt ảnh kéo/hạ móc và khi chưa có vị trí vừa đáp an toàn vừa giữ tháp cân bằng;
không thể hứa mọi block đều được thả ngay khi xuất hiện.

Chỉ thao tác bằng `page.mouse.click`. Không cài hook/override, gọi hàm chơi game,
sửa điểm/state hoặc tự gửi packet. Điểm là số tầng thật do client gửi khi thua.
Để ván kết thúc bình thường trước khi đóng trình duyệt.

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--profile PATH` | bắt buộc | Profile đăng nhập |
| `--games N` | 0 | Số ván do bạn tự bắt đầu; 0 = theo dõi liên tục |
| `--latency MS` | 0 | Độ sớm ban đầu; tự hiệu chỉnh theo vị trí thả thật |
| `--timeout SEC` | 0 | Thời gian chờ bạn bắt đầu; 0 = không giới hạn |
| `--cdp-port PORT` | 0 (tắt) | Cổng debug Chrome, chỉ dùng khi cần kiểm tra |

Log `.tmp/minigame/tower-runtime-<profile>-<time>/state.jsonl` gồm state khi phát hiện bạn bắt đầu, khi móc sẵn sàng,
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

## Tăng tốc và nén clip quay màn hình macOS (local)

Chỉ xử lý bằng FFmpeg trên máy, không upload clip. Giữ nguyên file gốc và độ phân
giải; xuất H.264 MP4, 30 FPS, bỏ toàn bộ tiếng. `-crf 20 -preset slow` ưu tiên hình
rõ với dung lượng nhỏ; đây là nén có mất dữ liệu, không phải lossless. `-n` tránh
ghi đè file đã có. Cần cài `ffmpeg` và `ffprobe` trước khi chạy.

Ví dụ bản ×4:

```sh
video_dir="$HOME/Pictures/screenshot"
ffmpeg -n -nostdin -i "$video_dir/too-heavy.mov" \
  -map 0:v:0 -vf 'setpts=(PTS-STARTPTS)/4,fps=30' -an \
  -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p \
  -map_metadata -1 -movflags +faststart "$video_dir/too-heavy-4x-small.mp4"
```

Tăng tốc **output ×4 thêm ×2** → bản **×8 so với gốc**:

```sh
ffmpeg -n -nostdin -i "$video_dir/too-heavy-4x-small.mp4" \
  -map 0:v:0 -vf 'setpts=(PTS-STARTPTS)/2,fps=30' -an \
  -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p \
  -map_metadata -1 -movflags +faststart "$video_dir/too-heavy-8x-small.mp4"
```

Nếu làm lại từ đầu, dùng thẳng file gốc với `setpts=(PTS-STARTPTS)/8,fps=30`
để tránh nén qua hai lần. Clip ×4 dài khoảng 1/4 gốc, ×8 dài khoảng 1/8 gốc;
30 FPS ở đây là FPS của video sau khi tăng tốc.

Xem metadata và kiểm tra giải mã, toàn bộ vẫn local:

```sh
ffprobe -v error -show_entries format=duration,size:stream=codec_type,width,height,avg_frame_rate \
  -of json "$video_dir/too-heavy-8x-small.mp4"
ffmpeg -nostdin -v error -i "$video_dir/too-heavy-8x-small.mp4" -f null -
```

Lượt thử 2026-12-03: file native macOS `too-heavy.mov` 1,685 GB, 18:32,81,
788×1354 → bản ×4 83,6 MB, 4:38,20, cùng độ phân giải và không có audio
(giảm khoảng 95%). Kiểm tra giải mã không lỗi; SSIM trên mẫu 2 giây so với
bản gốc đã đồng bộ ×4 là 0,9961, chỉ phản ánh mẫu đó.
Bản ×8 tạo từ output ×4: 45,1 MB, 2:19,10, 788×1354, 30 FPS, không có audio;
kiểm tra giải mã không lỗi. Cả ba file được giữ riêng.
