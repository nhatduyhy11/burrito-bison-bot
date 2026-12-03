# Mini game "Xây Nhà Mơ Ước" (TowerGame) — review để viết self-play

Nguồn: capture `.tmp/minigame/pdd-20261201-104046/` (profile pdd, 2 ván: 1 tầng, 6 tầng)
+ bundle `.tmp/bundle/sea/index.accf8/modules/` (fetch 2026-12-01, codeVersion 66995). So với
bản cũ `main.1377a`, 7 module TowerGame/BlockComp/HookComp/LineComp/ActViewTowerEvn/
TowerGameConst/BackgroundComp y hệt; ActViewTowerGame chỉ đổi tên biến minify → cơ chế
dưới đây vẫn đúng.

## 1. Game là gì

- View `ActViewTowerGame` (skin `ActViewTowerGame_1021`, gắn với activity LabourDayDrawAct),
  activity code `1311332` (đúng với capture). Logic: `TowerGameModule` (singleton
  `TowerGame.Ins`), `BlockComp`, `HookComp`, `LineComp`, `ActViewTowerEvn`.
- Port của game xếp tháp HTML5 kinh điển: móc đung đưa treo 1 block, **tap (TOUCH_END) vào
  vùng `evn`** → block rơi thẳng xuống, x giữ nguyên tại khoảnh khắc tap.
- **Chết ngay ở lần trượt đầu tiên** (`failedCount >= 1` → end). Điểm = số tầng
  (`successCount`). "Hoàn hảo" chỉ là hiệu ứng, **không cộng điểm**, không nới block.

## 2. Luồng người chơi (từ capture)

1. Lobby → mở event (`actView1021`) → vào game (`ActViewTowerGame_1021`, nút `btn_start`).
2. Bấm `btn_start` → gửi `DoCommonOperation {code:1311332, jsonArgs:{id:1}}`
   → server trả `value` (ví dụ -20 / 10; là salt cho điểm, xem §4).
3. Mỗi tầng: block xuất hiện trên móc (khoảng 500ms hạ móc) → tap → rơi → đáp. Trong
   500ms móc kéo lên, tap bị bỏ qua (`getHookStatus() != hookNormal`).
4. Trượt → block đổ → gửi `{id:2, score:[...]}` → popup kết quả
   `battle_view_result_activity` → đóng popup để về màn chính của game (chơi tiếp bằng
   `btn_start`).
5. Các op khác của view: `{id:3, code}` nhận mốc thưởng tích luỹ, `{id:4}` nhận thưởng ngày
   (`dMaxScore >= historyRewardScore`). Nút `btn_task` mở task liên kết.

## 3. Cơ chế chính xác (từ source)

Toạ độ là toạ độ thiết kế của node, gốc ở tâm, bề rộng sân chơi khoảng ±360.

- **Swing**: `angle(t) = A · sin(performance.now()/400)`, với
  `A = ±(20..25)°` random dấu mỗi block (`hardMode` = 90° nhưng không chỗ nào bật).
  Block x = `-(hookX + R·sin(angle))`, hookX = 0, R = chiều cao móc (`ropeHeight`).
  → chu kỳ ≈ **2513ms**; block qua tâm (x=0) mỗi ≈ **1257ms**, nhanh nhất ở tâm
  (≈ R·A/400 px/ms), chậm nhất ở 2 biên.
- **Đáp** (`checkCollision`, so với `line.x` = x của block đỉnh, `w` = blockWidth):
  - `|dx| < 0.05w` → **perfect**; `|dx| <= 0.5w` → land (+1);
  - `0.5w < |dx| <= w` → xoay và rơi → **thua**; `|dx| > w` → rơi luôn → **thua**.
  Cửa sổ land rộng (±0.5w ≈ ±1/4 màn hình) → chơi "đủ đúng" rất dễ; khó là **giữ lâu**.
- **Trôi tháp (rủi ro thật)**: từ tầng ≥ 5, line và mọi block đã đáp trượt ngang
  `0.004·cos(t/200)·blockOffsetX` mỗi frame, với
  `blockOffsetX = n · Σ(x các block đã đáp) / 5`. Lệch tích luỹ ⇒ biên độ trôi tăng theo
  n·Σx; mép block đỉnh vượt ±360 (tâm vượt ±(360−w/2)) ⇒ đổ tháp ⇒ thua.
  Tốc độ trôi tính theo **frame**, không nhân dt, nên phụ thuộc FPS. Ở 60fps, tháp dao động
  quanh một tâm với biên độ ≈ 0.048·blockOffsetX.
  → **Chiến lược tối ưu = giữ Σx ≈ 0**: đáp gần x=0 tuyệt đối, và nếu Σx đã lệch thì
  chủ động đáp hơi phía ngược lại (vẫn trong ±0.5w của line) để kéo Σx về 0.
- Rơi: x không đổi khi rơi, nên chỉ cần chọn đúng thời điểm tap. Thời gian rơi chỉ quan trọng
  khi tháp đang trôi (n ≥ 5): khi đó lấy `line.x` dự đoán **tại lúc chạm**, không phải lúc tap.

## 4. Điểm gửi lên server — chỉ để hiểu, KHÔNG khai thác

`encodeScore`: đảo chữ số của `successCount`, mỗi ký tự → `charCode + value`
(ví dụ 1 tầng, value -20 → `[29]`; 6 tầng, value 10 → `[64]`, khớp capture). Server có vẻ tin
điểm client gửi lên. **Không sửa hay giả gói tin này** (quy tắc an toàn của repo, rủi ro bị
ban). Cả 2 nhánh đều chỉ dùng tap thật và để client tự gửi điểm như người chơi.

**Branch C (bbb-6k5.2), chỉ trên account bỏ đi p535, 2026-12-01:** đã xác nhận server
**không kiểm tra** số tầng lúc nhận. Script `mini-script/tower-c/submit.py`: start thật →
đáp block 1 ở biên (swing tối đa ~0.43w nên block 1 không thể trượt khỏi nền) → giữ ván
N×2.5s → `setVariable(successCount, N)` → tap block 2 ở biên đối diện (dx ~0.7–0.8w) → game
tự gửi `{id:2}`. Kết quả: N=50 (127s, 1 tầng thật) và N=100 (252s) đều `err 0`;
`maxScore`/`dMaxScore` lên đúng N, `totalScore` cộng dồn (150), `achieveIntegral` 0 → 20
(mốc thưởng tích luỹ nhận điểm giả). Chưa test thời gian ván ngắn bất thường; chưa biết có
phạt về sau. Trong ván, ngoài `{id:1}`/`{id:2}` client không gửi gì cho minigame.

**Override mode** (`mini-script/tower-c/override.py`, cùng ngày, p535): bọc
`TowerGame.prototype.addFailedCount`, nên mọi ván kết thúc dưới `--target` đều gửi `--target`
(ván tự đạt target thì giữ nguyên điểm thật). Nếu ván ngắn hơn `target × --sec-per-floor` thì
đóng băng màn chơi và giữ gói đến khi đủ giờ. Có thanh trạng thái trên màn hình và
`latest.png` mỗi 3s. Chế độ chơi: `--play manual` (tay) hoặc `--play cv` (bot nhánh A, chưa
chạy thử). Chặn pdd/pmain. Kết quả: ván tay 2 tầng thật, 243s → gửi 200 (`score:[50,50,52]`,
salt 2) → `err 0`, `maxScore`/`dMaxScore` 100 → 200, `totalScore` 352; sau đó nhận 3 mốc thưởng
`{id:3}` (10100/10070/10030, item 30050047) thành công.

## 5. Nhánh A — OpenCV, chơi như người

Không đọc runtime, chỉ có ảnh + click.

- **Nhận màn**: template cho màn chờ (`btn_start`, panel thông tin), màn đang chơi (bảng
  "số tầng"), popup kết quả. Chạy cửa sổ đủ lớn (capture hiện chỉ khoảng 200px chiều ngang
  game, quá nhỏ để đo chính xác).
- **Theo dõi block đang treo**: crop dải trên (vùng móc), tìm block theo template/màu viền
  mái. Lấy chuỗi `x(t)` vài trăm ms → fit hình sin chu kỳ đã biết 2513ms (chỉ còn biên độ +
  pha) → dự đoán lần qua mục tiêu kế tiếp.
- **Mục tiêu**: tâm block đỉnh tháp (detect ở dải giữa/dưới). Đơn giản nhất: tap lúc block
  qua x của block đỉnh; mức tối ưu: áp dụng điều chỉnh Σx≈0 ở §3 bằng x ước lượng của từng
  tầng đã đáp.
- **Độ trễ**: đo latency screenshot → click (template của hiệu ứng "Hoàn hảo"/"+1" giúp tự
  hiệu chỉnh), tap sớm hơn đúng lượng đó. Cửa sổ land rộng nên sai vài chục ms vẫn qua;
  perfect cần sai số dưới khoảng ±60ms.
- **Giới hạn**: tầng ≥ 5 phải ước lượng thêm pha trôi `cos(t/200)` từ chuyển động của tháp.
  Đây là phần khó nhất cho CV, nên kỳ vọng ván dài sẽ kém nhánh B.
- Tích hợp: làm 1 flow trong `tools/hauntedroom/flows`, dùng primitive `core/vision`,
  `core/template`, `core/mouse`.

## 6. Nhánh B — đọc state từ source/runtime, tính tối ưu

Không cần đoán bằng ảnh: mọi biến nằm trong `cc.js.getClassByName`/`__require("TowerGameModule").TowerGame.Ins`.

- **Đọc (chỉ đọc)**: `getVariable(initialAngle|blockWidth|ropeHeight|successCount|hookInstanceX)`,
  `lineNode.x/y`, `blockOffsetX`, block hiện tại (`getInstance("block_"+blockCount)` →
  `BlockComp.blockStatus`), cùng đồng hồ `performance.now()` của page.
- **Tính**: giải `x(t) = target` trên hàm sin đã biết để có thời điểm tap chính xác (đến
  từng ms); `target` = `line.x` dự đoán lúc chạm (gồm cả trôi khi n ≥ 5), cộng bias
  để kéo Σx về 0. Có thể mô phỏng offline cả ván (port `BlockComp` + `TowerGame`
  sang Python/JS thuần) để tìm chính sách bias tốt nhất và độ sâu tối đa khả thi.
- **Thực thi**: vẫn click chuột thật vào vùng `evn` (Playwright mouse) vào đúng thời điểm
  tính được, trừ latency đo được. **Không** gọi `clickGame()`, không patch hàm game, không
  sửa `successCount`, không gửi `DoCommonOperation` tay. Gói tin phải giống người chơi.
- Rủi ro: bundle đổi theo đợt deploy, nên neo vào tên class/field (minify giữ tên), không neo
  vào offset. Fetch bundle mới và diff 5 module trên trước khi code.

## 7. So sánh nhanh

| | A: OpenCV | B: đọc runtime |
|---|---|---|
| Độ chính xác tap | ±1–2 frame + nhiễu detect | đến từng ms (chỉ còn latency click) |
| Tầng ≥ 5 (trôi) | khó, phải ước lượng pha | chính xác, có thể tối ưu Σx |
| Phụ thuộc | template/skin (skin đổi theo event: `_1010/_1021/_161/_138`) | tên class trong bundle |
| Dùng lại | pattern cho mini game khác | chỉ game này (nhưng cách làm dùng lại được) |

## 8. Còn mở

- Kích thước thật (`blockWidth`, `ropeHeight`, chiều cao `evn`) chưa đo; đọc runtime một
  lần khi ở màn game.
- Giới hạn lượt chơi/ngày và chi phí mỗi lượt chưa rõ (capture không thấy trừ vật phẩm);
  check config `t_atv1311332_key` trước khi cho bot loop.
- "Đổ tháp" khi block đỉnh vượt ±360 chưa thấy trong capture (ván dừng ở 6 tầng do trượt).

## 9. Nhánh B đã triển khai (bbb-7ba, 2026-12-02)

- Entry: `mini-script/tower-runtime/tower_runtime.py`; hướng dẫn
  `mini-script/README.tower-runtime.md`. Độc lập với nhánh CV/C, chỉ phụ thuộc Playwright.
- Đọc state bằng evaluate thuần, không inject helper/hook vào page. Navigation đọc cây
  Cocos, đổi tọa độ world → CSS theo viewport/canvas; mọi action là mouse click thật.
- Đọc tổng x từ `blockDropXStore`, không cộng lại x của các block đã trôi. Tìm nghiệm
  đầu tiên trong một chu kỳ, mục tiêu −Σx được giới hạn ±0.30w quanh line dự đoán
  lúc chạm; chỉ chấp nhận đáp trong ±0.40w và tâm cách biên đủ nửa block.
- Mô hình rơi lấy `ay = 0.0003*EvnHeight/fpsCount`, y của swing tại lúc thả, thêm
  2 frame cho BEFORE_DROP và collision check trước cập nhật y. Trôi là tổng cos rời
  rạc theo frameMs, chưa biết chính xác phase frame kế tiếp/FPS tương lai.
- Đọc lại sát crossing; hiệu chỉnh click lead từ x thả thật (hiệu tổng x giữa hai tầng).
  Không chờ một vòng swing để lấy mẫu. Nghiệm có độ phân giải dưới ms nhưng thực thi
  vẫn chịu jitter và lượng tử frame; không khẳng định tối ưu toàn ván.
- Live client 2026-12-02 vẫn tải `assets/main/index.accf8.js`, khớp mirror đã diff
  trong bbb-6k5.1; không cần tải lại bundle không đổi.
- Kiểm thử: nghiệm tâm đầu tiên, tổng drift khớp vòng lặp ở 30/60/120 FPS, bù Σx
  ở cả hai dấu, 200 tầng có sai số click cố định, từ chối state không hợp lệ/mục tiêu
  không thể đáp; CLI chạy được từ cwd khác.
- Chạy thật p535: bot tự mở event/start, đáp 60 tầng không trượt, |Σx| tối đa
  10.19 (w=382), Σx ở tầng 60 = +4.68, khoảng 30 FPS. Sau đó dừng điều khiển
  của bot và click thả lệch thật để kết thúc lượt thử; tầng 61 đáp lệch làm tháp đổ,
  client hiện popup 61 tầng. Đây là lượt thử giới hạn, không phải trần năng lực bot.
  Log: `.tmp/minigame/tower-runtime-p535-20261202-213848/state.jsonl`.

### Follow-up 2026-12-03: tự bắt ván, giảm lắc thừa

- Người dùng tự navigation/start/đóng kết quả; bot chỉ observe `gameStartNow` và
  tiếp quản release. `--games 0` và `--timeout 0` mặc định chờ liên tục.
- Bản đầu §9 tìm đúng nghiệm -Σx. Khi hookNormal tới sau nghiệm một chút, vẫn chờ
  giao tiếp theo dù block còn trong vùng đủ tốt: đây là một nguyên nhân lắc thừa.
- Thay bằng thời điểm đầu tiên trong cửa sổ ±0.08w quanh target, cho phép click ngay
  khi state hiện tại đã hợp lệ. Ngoài margin đáp ±0.40w, chặn cả biên toàn bộ sway
  sau đáp: excursion tối đa = 0.004·|B_next| / |sin(frameMs/400)|, B_next=(n+1)(Σx+x)/5.
  Biên giả định FPS không đổi; vẫn không khẳng định loại bỏ mọi chờ khi chưa đủ an toàn.
- Thêm regression: sẵn sàng 45ms sau giao tâm phải thả ngay, không chờ giao kế;
  trạng thái idle/start button/result chỉ được quan sát, không click.
- Quay live p535 (bạn tự start) 10.000s, 640×704, 30fps, tầng 3→8:
  `.tmp/minigame/tower-runtime-p535-20261203-052647/proof/proof-10s.mp4`.
  Tầng 5/6 thả ngay khi ready; tầng 4/7/8 chờ lần lượt 1036/1164/1214ms do
  residual nếu thả ngay = 94.59/63.66/48.10, vượt cửa sổ 30.56.
  Đây là giới hạn của chính sách cân bằng đã chọn, KHÔNG phải bằng chứng rằng
  mọi lần chờ đều bắt buộc về mặt vật lý hay không còn swing thừa toàn cục.
  `proof/timing.json` lưu các số đo; clip giữ tốc độ thật, không cắt giữa cảnh.
  (Log và clip của mục này không còn trong `.tmp`.)

### Review 2026-12-03: trần 507 tầng và sửa

- Mô hình vật lý đã đối chiếu lại với bundle `main.accf8` và khớp (swing, y lúc thả,
  rơi, trôi theo frame, `blockOffsetX`, kiểm tra tường).
- Chạy thật p535 với bản cũ: 507 tầng/964s, thua do tháp trôi đâm tường. Sai số x thả
  thật có độ lệch chuẩn 4.8px (max 12). Hình học: w=382, h=278, rope=450, EvnHeight=1680,
  khoảng 30 FPS. Log: `.tmp/minigame/tower-runtime-p535-20261203-104256/state.jsonl`.
- Nguyên nhân: cửa sổ Σx cố định ±0.08w nên Σx dao động ±40, mà bias = n·Σx/5, nên ở n≈500
  dao động khoảng 190px. Guard tường tính trên x kế hoạch nên lần lệch +10px cuối cùng
  vượt qua.
- Sửa: cửa sổ Σx `min(0.08w, max(8, 250/(n+1)))`, guard tường chừa thêm 10px sai số.
  Khi hết cửa sổ an toàn thì thả ở thời điểm có margin tốt nhất, không raise (raise làm
  đóng browser và mất điểm). Snapshot có FPS sai thì đọc lại; click bị bỏ qua thì retry
  sau 300ms; `lead` chỉ học từ tap có hẹn giờ.
- Mô phỏng frame-level dùng hình học thật: bản cũ được 472–554 tầng (khớp live), bản sửa
  1053–1482 tầng. Trần còn lại do sai số thả khoảng 5px nhân n.
- Chạy thật p535 với bản sửa: 1649 tầng trong 70 phút, tháp vẫn đứng (bias khoảng 840)
  thì Chrome bị đóng từ ngoài, nên ván không có kết quả. Sai số thả có độ lệch chuẩn 4.7px
  (max 20.9). Có 4 snapshot bị `skip` (frame 87–1037ms), mỗi lần như vậy bản cũ sẽ crash.
  Từ tầng 1517 guard báo không có cửa sổ an toàn (margin −3…−13px) nhưng vẫn đáp được,
  vì phần chừa 10px đã dư. Log: `.tmp/minigame/tower-runtime-p535-20261203-111727/state.jsonl`.

## 10. Bản offline độc lập (bbb-6k5.4, 2026-12-03)

- `mini-script/tower-sim/`: port luật chơi sang JS thuần (không Cocos, không asset, không
  server); hướng dẫn `mini-script/README.tower-sim.md`. Có trang canvas để chơi tay/tự chơi
  và runner headless để thử policy offline.
- Đối chiếu log tower-runtime: swing < 0.16px, đáp đúng +h, trôi tháp lệch ~0.4% (p50).
- Headless cho thấy `balance` (Σx → 0) vẫn sập ở khoảng 2000 tầng (30fps, jitter 8ms) vì
  `blockOffsetX = n·Σx/5` tăng theo n; muốn đi xa hơn cần giữ Σx sát 0 hơn khi n lớn.
