# TowerGame — hướng dẫn sử dụng

Chạy lệnh từ thư mục gốc repo. Máy cần có `uv` và Google Chrome.
`--profile` là thư mục lưu đăng nhập: dùng lại thư mục đó cho những lần sau.
Đóng các cửa sổ Chrome đang dùng cùng profile trước khi chạy; đăng nhập nếu được yêu cầu.

## OpenCV — bot tự chơi

Bot tự vào game, canh vị trí và click để xếp tháp. Điểm là số tầng chơi được.

```sh
uv run python mini-script/tower-cv/tower_cv.py --profile .tmp/pdd --games 1
```

| Tham số | Mặc định | Khi nào chỉnh |
|---|---|---|
| `--profile PATH` | Bắt buộc | Chọn thư mục lưu đăng nhập của tài khoản. |
| `--games INT` | `1` | Số ván muốn bot chơi liên tiếp. Ví dụ `--games 5`. |
| `--latency FLOAT` | `40` ms | Chỉnh thời gian click sớm nếu bot thường thả lệch. Bot tự hiệu chỉnh trong 4 tầng đầu; thường cứ để mặc định. |

Chơi đủ số ván thì trình duyệt tự đóng. Đợi ván kết thúc để điểm được gửi;
đóng giữa ván sẽ mất điểm ván đó.

## Brute force — đặt điểm mục tiêu

Chế độ này sửa điểm ván kết thúc lên `--target` nếu điểm thực tế thấp hơn.

Để bot tự chơi và áp dụng điểm mục tiêu:

```sh
uv run python mini-script/tower-c/override.py --profile .tmp/p535 --target 200 --play cv --games 1
```

Nếu muốn tự chơi bằng tay:

```sh
uv run python mini-script/tower-c/override.py --profile .tmp/p535 --target 200 --play manual
```

| Tham số | Mặc định | Khi nào chỉnh |
|---|---|---|
| `--profile PATH` | Bắt buộc | Thư mục lưu đăng nhập của tài khoản muốn dùng. |
| `--target INT` | Bắt buộc | Điểm mục tiêu, ví dụ `--target 200`. Ván đạt cao hơn giữ điểm thực tế. |
| `--play cv` hoặc `--play manual` | `manual` | `cv`: bot tự chơi; `manual`: bạn tự chơi. |
| `--games INT` | `1` | Số ván tự chơi, chỉ áp dụng với `--play cv`. |
| `--sec-per-floor FLOAT` | `2` giây | Thời lượng tối thiểu trước khi gửi điểm = target × giá trị này. Ví dụ target 200 và giá trị 2 thì tối thiểu 400 giây từ đầu ván. Bot runtime thật cần khoảng 1.9–2.5 giây mỗi tầng, nên giá trị thấp hơn 2 là nhanh hơn mức chơi được. |
| `--latency FLOAT` | `40` ms | Chỉnh thời gian click sớm khi dùng `--play cv`, như chế độ OpenCV. |

Khi ván kết thúc sớm, game đứng chờ và banner đếm ngược thời gian còn lại.
Đợi hết đếm ngược và hiện kết quả rồi mới đóng hoặc tải lại trang.
Ở chế độ `manual`, đóng trình duyệt khi muốn dừng.

## Trợ giúp

Thêm `--help` vào lệnh để xem toàn bộ tham số.
Ảnh và log được lưu trong `.tmp/minigame/`; đường dẫn cụ thể được in khi chạy.

[Tài liệu cho dev](docs/tower-cv-dev.md): tham số tinh chỉnh OpenCV, cơ chế game,
chi tiết log, capture và script test điểm.
