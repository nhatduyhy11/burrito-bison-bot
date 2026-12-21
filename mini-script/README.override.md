# Override điểm minigame hoạt động (dùng chung)

`mini-script/override/` (bbb-1zz): một lõi chạy trong page cộng một adapter nhỏ cho mỗi game.
Áp dụng cho các minigame hoạt động kết thúc ván bằng `DoCommonOperation {id:2, score:encodeScore()}`.
`encodeScore` đảo ngược chữ số của điểm, rồi cộng vào mã mỗi ký tự giá trị `value` (salt) mà server trả về
ở `{id:1}`.

Khi cửa sổ còn mở, mọi ván kết thúc **dưới** `--target` đều được báo là `--target`. Script đặt lại
điểm ngay trước khi chính code game mã hoá và gửi, nên gói tin là của client (đúng format, đúng
salt, đúng thứ tự). Ván ngắn hơn thời lượng tối thiểu thì giữ gói lại cho đến khi đủ giờ, banner
trên màn hình đếm ngược. Ván tự đạt target thì giữ nguyên. Bạn tự chơi, đóng cửa sổ để dừng.

> Điểm vẫn là giả. Mới chỉ xác nhận server không kiểm tra với Tower (account bỏ đi p535).
> Game khác chưa được kiểm chứng, nên chạy thử trên account bỏ đi trước.

```powershell
uv run python mini-script/override/minigame_override.py --game bird --profile .tmp/p535 --target 50
```

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--game {tower,bird}` | Bắt buộc | Game cần override. |
| `--profile PATH` | Bắt buộc | Thư mục Chrome persistent. |
| `--target INT` | Bắt buộc | Điểm báo cáo cho các ván kết thúc dưới mức này. |
| `--sec-per-point FLOAT` (`--sec-per-floor`) | theo game | Thời lượng tối thiểu = target × giá trị này (giây). |
| `--url` | trang VN | URL game. |

Output nằm ở `.tmp/minigame/ovr-<game>-<profile>-<stamp>/`: `events.jsonl` (gồm sự kiện `ovr` và
gói `CommonOperation`) và `latest.png` mỗi 3 giây. Đợi hết holding và hiện popup kết quả rồi mới
đóng hoặc reload trang.

Tower có thêm `--play cv` qua `tower-c/override.py` (xem [docs/tower-cv-dev.md](docs/tower-cv-dev.md)).

## Các game

| Game | Activity | Hàm bị bọc | Điểm | Thời lượng tối thiểu mặc định |
|---|---|---|---|---|
| `tower`: TowerGame | 1311332 | `TowerGame.prototype.addFailedCount` | `successCount` | target × 2s; khi giữ gói thì đóng băng bằng `gameStartNow=false` |
| `bird`: MiniGameBird | 1014333 | `MiniGameBirdView.prototype.onResult` | `birdViewComponent.point` | **0**: đè điểm và gửi ngay khi ván kết thúc. Chỉ giữ gói nếu truyền `--sec-per-point` (target × giá trị đó) |

Bird: theo quyết định ngày 2026-12-21, mặc định không chờ, ván kết thúc là gửi target luôn. Tham khảo:
khoảng sinh ống = `tubeWidth / velocity × (1+xSpacing)`, khoảng 2s với `params` live `[250,1.8,90]`.
Khi đến `onResult`, ván đã tự dừng (`BirdGlobal.started=false`, `lock=true`). Nếu có giữ gói
(`--sec-per-point`), script chặn `onClickClose`, vì lúc đó đóng view không cần xác nhận và sẽ mất gói.
Capture thụ động trên pmain ngày 2026-12-21 (`.tmp/minigame/pmain-20261221-133616/`): ván 4 điểm,
`{id:1}` → `value -29`, `{id:2, score:[23]}` → `err 0`. Ngoài 2 gói này client không gửi gì khác.

## Thêm game

Viết adapter trong `override/games.js`. Các trường được mô tả ở đầu file:
- `ready`: chỉ kiểm tra code game đã load hay chưa, không ép `__require` module lúc login.
- `proto`, `method`: hàm gửi điểm.
- `running`: cạnh lên của hàm này đánh dấu lúc bắt đầu ván.
- `getScore`, `setScore`.
- Tuỳ chọn: `active`, `hold`, `beforeSend`, `guard`.
- `minSeconds`.

Thêm tên game vào `GAMES` trong `minigame_override.py` và thêm kịch bản vào
`tests/js/override_core_harness.cjs`.

Còn 2 game trong bundle (cả `main.accf8` và `main.fe78f`) gửi điểm cùng kiểu nhưng **chưa có adapter**:

- `ActView384` (game ghép quả, có vật lý). Chỗ gửi là `gameEnd()`, đã có sẵn cờ `_is_send`. Điểm là `_score`, gói tin còn
  gửi `num: _maxLevel`, nên điểm giả phải hợp lý với level cao nhất. Ván có thể lưu lại rồi chơi tiếp
  (`_saveData`), nên thời lượng ván không dùng được làm mốc.
- `ActChessView` / `ActChessModule`. Chỗ gửi là `_onGameEndOperate()`. Điểm là damage
  (`ActChessModule.m_damageNum`, lấy qua `getEndNum()`). Ván bị giới hạn theo số lần click và theo đồng hồ, nên mốc
  hợp lý là số click chứ không phải giây.

Nhóm `MiniGame*` (Jump/Match3/Puzzle) không gửi điểm mà xin thưởng theo màn qua
`MiniGameProxy.GetMiniGameRewardRequest`, nên không dùng được override này.
