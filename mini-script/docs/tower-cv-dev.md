# TowerGame — tài liệu cho dev

Hướng dẫn chạy cho người dùng: [README chính](../README.tower-cv.md).
Tài liệu này giữ chi tiết triển khai, tham số tinh chỉnh, capture và công cụ test.

Cơ chế game và mô hình dự đoán: [review TowerGame](2026-12-01-tower-minigame-self-play.md).

Bot và công cụ standalone cho mini game TowerGame "Xây Nhà Mơ Ước" trong event, tách khỏi scope autobot
(`tools/hauntedroom`). Không import gì từ autobot; chỉ dùng chung `pyproject.toml` / `uv`
của repo, và ghi output vào `.tmp/minigame/`.

| Đường dẫn | Việc |
|---|---|
| `capture/minigame.py` | Capture thụ động khi người chơi tự chơi: frame, input chuột, component cc trên màn hình, message socket (`battle-hook.js` là bản copy từ `scripts/capture/`) |
| `tower-cv/tower_cv.py` | TowerGame "Xây Nhà Mơ Ước", nhánh A: OpenCV + click chuột thật. Kỷ lục 554 tầng (pdd, 2026-12-01) |
| `tower-c/override.py` | Nhánh C, **chỉ profile bỏ đi**: mọi ván kết thúc dưới `--target` gửi `--target` (giữ ván tối thiểu `target × --sec-per-floor`); `--play manual` hoặc `--play cv` |
| `tower-c/submit.py` | Nhánh C, bản test đầu: tự lái từng ván theo `--scores` |
| `tower-cv/templates/` | Template cắt ở viewport 640×703 |
| `docs/` | Review cơ chế game và hướng làm |

## Chạy nhanh

Chạy từ thư mục gốc repo, dùng `uv` và Google Chrome đã cài trên máy. `--profile`
là thư mục Chrome persistent (giữ đăng nhập); cần đăng nhập nếu profile chưa có session.
Đóng cửa sổ/process Chrome khác đang dùng cùng profile trước khi chạy.

```powershell
uv run python mini-script/tower-cv/tower_cv.py --profile .tmp/pdd --games 1 --latency 15
```

`15` ms là giá trị chọn cho ví dụ; mặc định của `--latency` là `40` ms.
Bot tự tìm đường từ lobby → event → TowerGame → bắt đầu chơi, dùng viewport 640×703
khớp các template. Điểm chỉ được gửi khi ván kết thúc. Bot chưa có cờ dừng sau ván
hiện tại; `--games` quyết định số ván chạy, kill giữa ván sẽ mất điểm ván đó.

Mỗi script đều hỗ trợ `-h` / `--help`, ví dụ:

```powershell
uv run python mini-script/tower-cv/tower_cv.py --help
```

## Tham số chung

Các tham số dưới đây có ở cả bốn script trong bảng trên.

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--profile PATH` | **Bắt buộc** | Thư mục Chrome persistent. Đường dẫn tương đối được resolve từ thư mục đang chạy lệnh. Nhánh C chỉ dùng profile bỏ đi; cả hai script C chặn tên thư mục `pdd` và `pmain`. |
| `--url URL` | `https://hauntedroomvnh5.joynetgame.com/` | URL mở khi khởi động. Với các script capture/nhánh C, cũng là tiền tố URL để lọc frame nguồn khi ghi event. |
| `-h`, `--help` | — | In hướng dẫn và thoát, không mở trình duyệt. |

## Bot OpenCV: `tower-cv/tower_cv.py`

Ngoài các tham số chung:

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--games INT` | `1` | Số ván tự chơi liên tiếp; hoàn tất thì đóng browser context. |
| `--latency FLOAT` | `40` | Số **ms** nhả chuột sớm trước thời điểm khối đi qua vị trí ngắm dự đoán. Đây là giá trị ban đầu; bot tự hiệu chỉnh trong 4 tầng đầu mỗi ván và giữ giá trị đã học sang ván sau. |
| `--fit-ms FLOAT` | `1300` | Khoảng thời gian mẫu tối thiểu (**ms**) trước khi fit quỹ đạo khối đang treo; đồng thời cần ít nhất 8 mẫu. Cửa sổ mẫu hiện giữ tối đa khoảng 2600 ms, nên đặt lớn hơn mức đó sẽ khiến bot không thả khối. |
| `--fall-ms FLOAT` | `600` | Thời gian rơi ước lượng (**ms**) trong dự đoán vị trí đỉnh tháp khi khối đáp xuống. Code dự đoán tại `now + 1000 + fall_ms`; đây không phải thời gian sleep sau click. |
| `--settle-ms FLOAT` | `1300` | Thời gian chờ (**ms**) sau khi nhả chuột trước khi đo vị trí khối đã đáp. |
| `--gain FLOAT` | `0.9` | Hệ số bù độ lệch tích lũy: vị trí ngắm ban đầu = tâm quỹ đạo − độ lệch tích lũy × gain. Tăng thì bù mạnh hơn. |
| `--slack FLOAT` | `0.3` | Giới hạn vị trí ngắm cách đỉnh tháp (vị trí dự đoán nếu có mô hình lắc), tính theo **bội số chiều rộng khối template**: `0.3` = ±30%. Sau đó còn bị giới hạn trong ±90% biên độ quỹ đạo. |

Ví dụ ghi rõ toàn bộ cấu hình mặc định:

```powershell
uv run python mini-script/tower-cv/tower_cv.py --profile .tmp/pdd --games 1 --latency 40 --fit-ms 1300 --fall-ms 600 --settle-ms 1300 --gain 0.9 --slack 0.3
```

Output: `.tmp/minigame/tower-cv-<profile>-<YYYYMMDD-HHMMSS>/` (giờ Việt Nam).
Console in `OUT`, log từng tầng và `DONE scores=[...]`; đây là số tầng **bot đếm**,
không phải điểm đọc từ server. Thư mục chứa `result_<ván>.jpg`, `fail_<ván>/`
(tối đa 90 frame gần nhất lúc game over), `floor_<tầng>.jpg` ở mỗi mốc 100 tầng
(cùng tên có thể bị ghi đè qua các ván), và `stuck.jpg` khi không nhận ra màn hình.

Nếu kẹt ở bước điều hướng, ghi hai tọa độ CSS pixel `x y` vào `<out>/click.txt`,
ví dụ `320 400`. Bot đọc, xóa file rồi click một lần trong lúc tìm nút bắt đầu;
cơ chế này không được xử lý trong vòng lặp đang chơi.

## Capture thụ động: `capture/minigame.py`

Người chơi tự thao tác, script chỉ ghi nhận. Ngoài các tham số chung:

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--fps FLOAT` | `4` | Tần suất chụp JPEG mong muốn, **frame/giây**; phải lớn hơn 0. Frame trùng bị bỏ qua, tốc độ thực tế còn phụ thuộc thời gian screenshot. |

```powershell
uv run python mini-script/capture/minigame.py --profile .tmp/pdd --fps 4
```

Output: `.tmp/minigame/<profile>-<YYYYMMDD-HHMMSS>/`, gồm `events.jsonl`
(message lobby/socket, input chuột, thay đổi component cc trên màn hình) và `frames/*.jpg`.
Đóng cửa sổ trình duyệt để dừng capture.

## Nhánh C override: `tower-c/override.py`

**Chỉ dùng profile bỏ đi**, ví dụ `.tmp/p535`. Khi cửa sổ này còn mở, mọi ván TowerGame
kết thúc dưới `--target` sẽ được sửa điểm thành target ngay trước khi client gửi;
ván tự đạt từ target trở lên giữ nguyên điểm. Nếu chưa đủ thời lượng tối thiểu,
game sẽ đứng chờ trước khi gửi điểm và hiện popup kết quả. Banner hiển thị trạng thái chờ.

Script kế thừa **toàn bộ tham số của bot CV** ở trên, thêm:

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--target INT` | **Bắt buộc** | Điểm báo cáo thay cho các ván kết thúc dưới mức này. |
| `--sec-per-floor FLOAT` | `1.0` | Thời lượng tối thiểu của ván bị override = `target × sec_per_floor` **giây**, tính từ lúc bắt đầu ván. Chỉ chờ phần thời gian còn thiếu. |
| `--play {manual,cv}` | `manual` | `manual`: tự chơi, đóng cửa sổ để dừng; `--games` và các tham số điều khiển CV không dùng ở chế độ này. `cv`: bot tự chơi `--games` ván với các tham số CV, rồi đóng context. |

```powershell
uv run python mini-script/tower-c/override.py --profile .tmp/p535 --target 200 --sec-per-floor 1 --play manual
uv run python mini-script/tower-c/override.py --profile .tmp/p535 --target 200 --sec-per-floor 1 --play cv --games 1 --latency 15
```

Output: `.tmp/minigame/tower-ovr-<profile>-<YYYYMMDD-HHMMSS>/`, gồm `events.jsonl`;
chế độ manual cập nhật `latest.png` khoảng mỗi 3 giây, chế độ CV ghi ảnh như bot CV.
Đợi hết trạng thái holding và popup kết quả trước khi reload/đóng cửa sổ để điểm được gửi.

## Nhánh C test từng điểm: `tower-c/submit.py`

**Chỉ dùng profile bỏ đi**. Người dùng mở event và vào màn hình TowerGame có nút bắt đầu;
script tự chạy lần lượt các ván theo danh sách điểm, chờ, sửa `successCount` trong client,
rồi click trượt để game tự gửi kết quả.

Ngoài các tham số chung, script này chỉ có:

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--scores INT [INT ...]` | **Bắt buộc** | Một hoặc nhiều điểm cần test, mỗi điểm chạy một ván theo đúng thứ tự. |
| `--sec-per-floor FLOAT` | `2.5` | Thời gian giữ trước cú click trượt = `điểm × sec_per_floor` **giây**, sau khi khối đầu tiên đã đáp. Khác với thời lượng tối thiểu tính từ đầu ván của `override.py`. |

```powershell
uv run python mini-script/tower-c/submit.py --profile .tmp/p535 --scores 50 100 150 --sec-per-floor 2.5
```

Output: `.tmp/minigame/<profile>-tc-<YYYYMMDD-HHMMSS>/events.jsonl`, gồm message
socket, snapshot activity trước/sau và reply kết quả. Script không nhận `--games`,
`--target`, `--play` hay các tham số CV. Chạy hết danh sách thì chờ 5 giây và đóng context.
