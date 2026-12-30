# Haunted Room Runner x

Bot tự động hóa Haunted Room bằng Playwright và OpenCV. Runner điều khiển trang
game trong một browser profile riêng, nhận diện màn hình/template từ screenshot
và gửi click qua Playwright; không điều khiển chuột ở cấp hệ điều hành.

Mã Burrito Bison cũ được giữ độc lập tại [`ref_cv/`](../ref_cv/README.md) để tham
khảo. Code và test ở root hiện chỉ dành cho Haunted Room.

## Quick start

Yêu cầu:

- Python `>=3.9`.
- [`uv`](https://docs.astral.sh/uv/) có trong `PATH`.
- Google Chrome đã được cài. Có thể dùng Edge hoặc Chromium qua tùy chọn CLI.
- Chạy mọi lệnh từ thư mục gốc của repo.

Cài dependency và mở runner:

```shell
uv sync
uv run python tools/hauntedroom_runner.py
```

Runner mở game tại `https://hauntedroomvnh5.joynetgame.com/` (hoặc server Trung
Quốc qua cờ `--cn`) với viewport mặc định `640x720` và profile
`.tmp/hauntedroom-profile`. Profile giữ cookie, localStorage và phiên đăng nhập
giữa các lần chạy. Không mở đồng thời hai runner dùng chung profile này.

## Cách vận hành

Với cấu hình mặc định `ACTION_LOOP_COUNT = 0`, runner vào standby và nhận hotkey
khi tab game đang focus:

| Hotkey | Khi runner idle |
| --- | --- |
| `Shift+1` | Chụp một frame, nhận diện màn hình hiện tại và chạy flow phù hợp. |
| `Shift+T` | Chạy train mode rồi auto-battle. |
| `Shift+5` | Lazy-load `--actions` rồi chạy action JSON lặp vô hạn cho đến khi dừng. |
| `Shift+9` | Chạy macro đặc biệt `spawn_exit_lvup`: vào room, bắt đầu battle, thoát room rồi lặp lại liên tục. |
| `Shift+8` | Lưu screenshot vào `tests/fixtures/hauntedroom-captures/`; không đổi trạng thái flow. |
| `Shift+0` | Dừng mềm flow hiện tại và quay lại standby. |

Khi hotkey trong game không phản hồi, focus terminal và bấm `Shift+\` (`|`),
không cần Enter, để remove rồi cài lại hotkey listener trên các frame hiện tại
của game page. Terminal chỉ log kết quả `[reinject]`, không in lại menu hoặc
đổi trạng thái flow. Cần restart runner một lần để dùng tính năng này.
| `Ctrl+C` | Đóng runner và browser. |

`Shift+1` dispatch theo kết quả detect:

| Màn hình | Flow được chạy |
| --- | --- |
| `home` | Start-auto loop: vào trận, chạy auto-map và lặp map. |
| `automap` | Chạy đúng một lượt auto-map. |
| `new_account` | Custom flow riêng cho tài khoản mới. Xem [tài liệu New Account](NEW_ACCOUNT_FLOW.md). |
| `research` | Research. |
| `artifact` | Artifact. |
| `exp_hero` | EXP available. |
| `hero_avail` | Hero breakthrough available. |
| `train` | Chạy train mode rồi auto-battle. |
| `unknown` | Chỉ ghi log, không khởi chạy flow. |

Khi auto-map hoặc start-auto đang chạy, các phím số được dùng làm control:

| Hotkey mặc định | Control |
| --- | --- |
| `Shift+1` | Pause/resume ngay tại checkpoint của flow. |
| `Shift+2` | Pause một lần khi gặp boss kế tiếp. |
| `Shift+3` | Pause một lần khi gặp final boss. |
| `Shift+8` | Chụp screenshot và tiếp tục flow. |
| `Shift+0` | Dừng flow, kể cả khi flow đang pause. |

Các Shift+digit khác bị bỏ qua trong lúc auto-map/start-auto giữ quyền điều
khiển. Hotkey dựa trên vị trí phím vật lý (`Digit0` đến `Digit9`, `KeyT`) và chỉ
hoạt động trong trang browser đang focus.

Tốc độ battle (dùng được cả khi flow đang chạy):

- `Shift+]`: bật x2.2; `Shift+'`: tăng thêm 0.3, tối đa x6.
- Trong auto-map/start-auto và vòng lặp `Shift+9`, bot nhớ mức đã chọn qua các map. Map mới giữ tốc độ
  mặc định đến khi game xác nhận **cửa của chính mình nâng cấp thành công**;
  bot áp lại mức đã nhớ ở lần kiểm tra tiếp theo (tối đa khoảng 5 giây, khi battle
  đang chạy). Nâng cấp của người khác, nâng cấp giường/hero và click chưa thành
  công không mở khóa speed.
- `Shift+[`: khôi phục tốc độ gốc của battle đang được tăng tốc, xóa mức đã nhớ
  và ngừng tự bật lại ở các map sau. Bấm lúc loading hoặc đang chờ cửa cũng có
  tác dụng hủy chế độ nhớ. Restart runner để nhận thay đổi code điều khiển speed.

## Tùy chọn CLI

Ví dụ thường dùng:

```shell
# Cách chạy thường dùng nhất
uv run python tools/hauntedroom_runner.py --dev-reload --profile .tmp/pdd

# Chạy trên server Trung Quốc (CN) thay vì server mặc định (VN)
uv run python tools/hauntedroom_runner.py --cn

# Hot-reload code/template/action giữa các lần khởi chạy flow
uv run python tools/hauntedroom_runner.py --dev-reload

# Dùng action JSON khác
uv run python tools/hauntedroom_runner.py --actions tools/json_macro/macro_simple.json

# Dùng Edge hoặc Chromium do Playwright quản lý
uv run python tools/hauntedroom_runner.py --browser msedge
uv run python tools/hauntedroom_runner.py --browser chromium

# Bật log/debug behavior của flow auto-map
uv run python tools/hauntedroom_runner.py --debug
```

Các option hiện có:

- `--actions`: action JSON được load khi bấm `Shift+5`, mặc định
  `tools/json_macro/macro.env.json`. File local này bị Git ignore; khởi tạo từ
  `macro_simple.json` và chỉnh tự do theo máy/phiên chạy.

Các macro tham khảo được track trong `tools/json_macro/`:

- `macro_simple.json`: click `(440, 500)` rồi đợi một giây.
- `macro_record.json`: chuỗi click/wait dài được ghi lại trước đây.
- `hauntedroom_actions.sample.json`: ví dụ phức tạp dùng template matching và
  blocker clearing.
- `--profile`: browser profile, mặc định `.tmp/hauntedroom-profile`.
- `--cn`: dùng server Trung Quốc (`https://hauntheroesweb.acenetgame.com/`). Mặc định runner dùng server Việt Nam (`https://hauntedroomvnh5.joynetgame.com/`).
- `--ygg2` mở game tại `http://sy.betainc.store/ygkksy2/index.php` với profile riêng `.tmp/ygg2-profile`. Đặt `YGG2_PASS`, `YGG2_ACCOUNT`, `YGG2_TOKEN` và `YGG2_TIMESTAMP` trong file local `env.ygg2` ở gốc repo, rồi chạy `uv run python tools/hauntedroom_runner.py --ygg2`. Runner tự nạp file này dù chạy từ thư mục khác; biến môi trường đã có được ưu tiên. Không cần truyền secret trên CLI hoặc thêm `--env-file`. Điền giá trị gốc của các tham số, runner tự mã hóa URL và dùng đúng timestamp đã cấp; giá trị trong file không được nội suy `${...}`.
- `--url` ghi đè URL đã chọn theo `--cn`, `--ygg2` hoặc VN mặc định.
- `--browser {chrome,msedge,chromium}`: Chrome là mặc định; `chromium` cần
  browser binary do Playwright quản lý (`uv run playwright install chromium`).
- `--width`, `--height`: viewport, mặc định `640x720`.
- `--headless`: chạy không hiện cửa sổ browser.
- `--dev-reload`: reload flow, vision, template và action liên quan mỗi lần
  `Shift+1` dispatch; các direct flow cũng reload module tương ứng.
- `--debug`: truyền debug mode vào train/auto-map/start-auto.

Xem help trực tiếp để tránh lệch với CLI:

```shell
uv run python tools/hauntedroom_runner.py --help
```

Vòng lặp phát triển khuyến nghị là chạy với `--dev-reload`, sau đó
`Shift+0` → sửa code/template/action JSON → dùng hotkey để chạy lại. Browser và
session được giữ nguyên. Nếu reload lỗi syntax/import/JSON, runner vẫn ở idle để
có thể sửa rồi thử lại.

## Runtime settings

Các switch không nằm trong CLI được khai báo tại
`tools/hauntedroom/settings.py`:

- `START_AUTO_HOTKEYS`: remap năm control của auto-map/start-auto. Giữ nguyên
  tên action, dùng năm digit khác nhau từ `0` đến `9`.
- `CAPTURE_HERO_FALLBACK_SCREENSHOTS`: lưu ảnh chẩn đoán vào
  `.tmp/hauntedroom-fallbacks/` khi hero selection phải fallback.
- `ENABLE_SCRIPT_INJECTION`: bật JavaScript/CSS guard cho profile popup và H5
  SDK iframe. Mặc định hiện là `False`; thay đổi setting này cần restart runner.

Ví dụ remap control:

```python
START_AUTO_HOTKEYS = {
    "pause_resume": "1",
    "pause_at_boss": "2",
    "pause_at_final_boss": "3",
    "stop": "0",
    "screenshot": "8",
}
```

Khi dùng `--dev-reload`, settings của auto-map được đọc lại trước khi bắt đầu
auto-map/start-auto mới.

## Action JSON

Action JSON định nghĩa chuỗi click/wait/template-matching chạy qua `Shift+5`,
chủ yếu phục vụ đoạn vào/ra room. Xem [ACTION_JSON.md](ACTION_JSON.md) để biết
đầy đủ bốn action type, các option được hỗ trợ và quy tắc timeout.

## Testing

Chạy toàn bộ test suite:

```shell
uv run python -m unittest discover -s tests -v
```

Fixture nằm trong `tests/fixtures/`. Xem [TESTING.md](TESTING.md) để chạy từng
nhóm test và biết quy ước quản lý screenshot.

## Cấu trúc chính

- `tools/hauntedroom_runner.py`: entrypoint, browser bootstrap và shutdown.
- `tools/hauntedroom/core/`: CLI, runtime, vision, template matching và mouse.
- `tools/hauntedroom/actions/`: model, loader và runner cho action JSON.
- `tools/hauntedroom/runner/`: standby controller, command registry, navigation
  và dev reload.
- `tools/hauntedroom/flows/`: các business flow.
- `tools/hauntedroom/flows/automap_support/`: phase/action/vision của auto-map.
- `tools/rooms/`: template PNG production.
- `tests/`: test và fixture regression.

## Tài liệu liên quan

- [Auto-map internals](AUTOMAP_FLOWS.md)
- [Map lifecycle](MAP_LIFECYCLE.md)
- [Hero level-up selection](../tools/rooms/automap/hero_levelup/README.md)
- [Testing](TESTING.md)
- [Troubleshooting](TROUBLESHOOTING.md)
- [Capture audit](CAPTURE_AUDIT.md)
- [Kiến trúc hiện tại](ARCHITECTURE.md)
- [ADR-001: Haunted Room package boundaries](adr/ADR-001-hauntedroom-package-boundaries.md)
- [Framework extraction backlog](planning/FRAMEWORK_EXTRACTION_HANDOVER.md)
- [Vision/OCR audit](audit/VISION_OCR_AUDIT.md)

## Giới hạn và lưu ý

- Template matching phụ thuộc viewport/scale và asset đã capture; giữ viewport
  đúng với môi trường tạo template để có kết quả ổn định.
- Screen auto-switch chỉ chạy flow khi detector nhận ra một màn hình đã map.
  Trường hợp `unknown` được lưu ảnh vào `.tmp/hauntedroom-fallbacks/` để debug.
- Runner chặn service worker trong automation context để tránh worker cũ làm
  kẹt navigation, nhưng vẫn giữ cookie/localStorage trong persistent profile.
- Nếu startup navigation timeout, runner tự thay tab và retry tối đa ba lần.
  Xem [TROUBLESHOOTING.md](TROUBLESHOOTING.md) trước khi xóa profile vì xóa
  `.tmp/hauntedroom-profile` sẽ mất session đăng nhập.

# TLDR
```
https://www.python.org/downloads/release/pymanager-263/
-> tải về
https://github.com/nhatduyhy11/burrito-bison-bot
-> download zip luôn, xả nén ko cần tên folder
pip install uv
python -m uv sync
python -m uv run python tools/hauntedroom_runner.py --profile .tmp/X
```

## Kiểm tra Python

Quét mọi file Python được Git theo dõi hoặc chưa track nhưng không bị gitignore,
bao gồm `tools`, `battle_sim`, `mini-script`, scripts và tests. Thư mục có
`pyproject.toml` riêng (`ref_cv/`) là project độc lập nên được bỏ qua:

```shell
uv run python scripts/check_python.py
```

Lệnh chạy Ruff và basedpyright ở mức `standard` theo `pyproject.toml`.
Mức này cho phép `Any` và không bắt buộc annotation ở mọi hàm; các kiểu đã biết,
đối số sai kiểu và truy cập giá trị có thể là `None` vẫn được kiểm tra.

Chạy tests của từng phần:

```shell
uv run python -m unittest discover -s tests
(cd scripts/sv_switch && uv run --project ../.. python -m unittest test_switch)
```
