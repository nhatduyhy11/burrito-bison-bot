# TowerGame — bản offline độc lập (bbb-6k5.4)

Port luật chơi của mini game TowerGame sang JS thuần. Không dùng Cocos, không dùng
asset hay bundle của game, không gọi server. Bỏ op bắt đầu (`{id:1}`) và op gửi điểm
(`{id:2}`); ván kết thúc ngay trên máy và chỉ báo số tầng.

Cocos trong game gốc chỉ có hai việc: gọi `update()` mỗi frame và vẽ sprite. Luật
chơi (swing hình sin, rơi, va chạm, trôi tháp) là toán thuần trong các module
`TowerGameModule`, `BlockComp`, `HookComp`, `LineComp`, `ActViewTowerEvn`, nên port
được nguyên vẹn. Port giữ đúng thứ tự update trong một frame và cơ chế
`setTimeMovement/getTimeMovement` của bản gốc, vì trôi tháp tính theo frame (phụ thuộc FPS).

## Chơi

Mở thẳng file `mini-script/tower-sim/index.html` trong browser (chạy được qua
`file://`), hoặc serve thư mục:

```sh
python -m http.server 8124 --directory mini-script/tower-sim
```

Bấm, chạm hoặc nhấn Space để thả block. Thanh dưới có chọn FPS (30 giống game đo được,
60, hoặc không giới hạn), bật **Tự chơi** và chọn policy. Kỷ lục lưu trong
`localStorage` của browser.

## Chạy headless

Chạy nhiều ván không cần browser và in phân bố số tầng:

```sh
node mini-script/tower-sim/headless.js --games 200 --fps 30 --policy balance --max-floors 3000 --jitter 8
```

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--games N` | 100 | Số ván |
| `--fps F` | 30 | Tốc độ frame giả lập |
| `--jitter MS` | 0 | Dao động ngẫu nhiên ± của khoảng cách frame |
| `--policy` | balance | `naive` thả vào tâm block đỉnh, `balance` kéo Σx về 0 |
| `--seed S` | 1 | Seed của ván đầu; ván thứ i dùng `S + i` |
| `--max-floors N` | 1000 | Dừng ván khi đạt số tầng này |
| `--verbose` | tắt | In từng sự kiện đáp/trượt/sập |

Tham khảo (40 ván, tối đa 500 tầng): `naive` sập tháp ở trung vị khoảng 100 tầng;
`balance` đạt đủ 500 ở cả 30 và 60 FPS. Ở 30 FPS, jitter 8ms, giới hạn 3000 tầng,
`balance` sập ở khoảng 1900–2150 tầng.

## Kiểm tra

```sh
node --test mini-script/tower-sim/tower_core.test.mjs
```

```sh
node mini-script/tower-sim/validate.js
```

`validate.js` so port với log thật của `tower-runtime` (`.tmp/minigame/tower-runtime-*/state.jsonl`).
Trên 2 log hiện có: x khi swing lệch dưới 0.16px (p99); line tăng đúng một chiều cao
block khi đáp, lệch dưới 0.8px (p99); trôi tháp giữa hai snapshot lệch 0.4% (p50), 2.4% (p90).
Phần lệch đến từ việc log không ghi pha frame.

## Khác với bản gốc

- Không có hình của game: block, móc, nền đều vẽ bằng canvas.
- Kích thước lấy theo số đo runtime: block 382×278, dây 450, nền 1680, vùng chơi 720×1280.
- Block đã rơi khỏi màn hình (`y < -840`) bị bỏ khỏi danh sách. Bản gốc vẫn update
  chúng, nhưng chúng không ảnh hưởng tới lối chơi; chỉ line và block đỉnh mới có tác dụng.
- Bot `tower-runtime` đọc cây node Cocos nên không chạy được trên trang này. Muốn thử
  chính sách, dùng `policy.js` và `headless.js`.
