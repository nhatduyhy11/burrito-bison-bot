# Sim offline YGG2 với pmain và guest

Snapshot kiểm tra ngày 06/12/2026: YGG2 `/ygkksy2/`, client **150415**, engine
`2.3.1-2_E150040_P150040_C150008`, config **weixin_150360**, map **trunk_141409**.
Bản này có vùng **YGG2** riêng trong Setup, port 8092 và cache `.tmp/battle_sim_ygg2/`.

## Dùng các bản đã chuẩn bị

Từ gốc repo:

```bash
uv run python battle_sim/sandbox --setup
```

Chọn **Vùng → YGG2**, sau đó chọn capture có nhãn:

| Nhãn | Dữ liệu account |
| --- | --- |
| `pmain-solo` | Espada, ID 51921435; đội hình campaign hiện có và roster 36 tướng |
| `guest-solo` | 弒神, ID 51729833; dữ liệu account trong Đêm Đỏ và roster riêng 36 tướng |
| `pmain-guest-blood` | Cặp Espada + 弒神, giữ quyền sở hữu từng tướng, chọn đội 3 + 3 |

Sau khi chọn capture, dùng **Nhập JSON** và nạp profile cùng nhãn trong
`.tmp/battle_sim_ygg2/profiles/` để khởi đầu đúng đội hình và tắt các override cũ.
Setup giữ tùy chỉnh khi đổi capture/vùng; chỉ đổi capture không tự xóa chúng.

Capture dùng làm nguồn account; mục **Màn chơi** chọn campaign hoặc Đêm Đỏ và ải cần thử.
Bản guest solo khởi đầu với ba tướng guest trong đội Đêm Đỏ cộng hai tướng có fightCap
cao nhất còn lại trong roster. Có thể chọn lại từ đủ 36 tướng trong Setup.
JSON profile tương ứng nằm trong `.tmp/battle_sim_ygg2/profiles/`; danh sách đường dẫn,
UUID và mục tương thích bị bỏ nằm trong `.tmp/battle_sim_ygg2/copies.json`.

## Kiểm tra ải campaign

Catalog sinh từ **AdventuretdLevelLO/AdventuretdRoundLO của YGG2**, không dùng catalog VN:
**440 ải (1–440)**, so với 400 ở snapshot VN `sea_67321` dùng để đối chiếu.
Có **50/400 ải chung** thay đổi thông số HP/hệ số HP hoặc hệ số sát thương; ví dụ
ải 400 có hệ số HP boss theo bậc cuối **2,95**, so với **2,75** ở VN. Không thể suy ra
độ khó YGG2 chỉ bằng số ải tương ứng trên VN.

Checker đối chiếu toàn bộ boss và loại quái của 440 ải với config YGG2, kiểm tra map và
chạy thử cả pmain/guest tại ải **1, 316, 440**. Trận campaign giữ các đồng đội robot từ
capture VN; chưa có capture YGG2 thật để khẳng định robot giống server YGG2.

## Kiểm tra Đêm Đỏ

Catalog sinh từ **TeamExpandLO/TeamExpandRoundLO của YGG2**:
**90 ải**, mã **1001–1090**, so với 80 ải ở VN. Trong 80 ải chung, **ải 40** đổi boss/round (khác biệt hiển thị được bỏ qua trong phép so); mã **1040** dùng boss **61072401** trên YGG2, so với **61071601** ở VN.
Checker đối chiếu showBoss/showCreep với tất cả round và kiểm tra toàn bộ map.

Ải 90 (`1090`) có boss **61071601** xuất hiện ở **190 giây**; ba mini boss
**61083202 / 61082302 / 61083702** lần lượt ở **40 / 90 / 140 giây**.
Đã chạy thử khởi tạo/phòng của cặp account ở các ải **1, 71, 90**; trận có thể thua
trước mốc 210 giây khi không xây/phát triển đội. Đây là kiểm tra hoạt động của engine,
không phải kết quả đánh giá đội hình hoặc so khớp trận thật trên server YGG2.

## Tương thích và giới hạn dữ liệu account

- Bản solo pmain dùng hóa thân **20200**, cấp 5; YGG2 không có `DermaStarLO 2020005`.
  Bản sao bỏ riêng mục này khỏi `summonerInfos`, ghi vào `omitted`. Không gán một hóa
  thân YGG2 có hiệu ứng khác để thay thế. Các chỉ số account đã capture được giữ lại.
- Nguồn solo pmain là capture ngày **26/11/2026**; roster đầy đủ của cả hai người
  lấy từ dữ liệu Đêm Đỏ gốc ngày **19/11/2026**, đã được chuyển khung version VN ngày 26/11.
  Vì vậy đây là bản sao dữ liệu capture hiện có, không phải trạng thái tài khoản mới nhất.
- Hook cũ cắt một số dòng chi tiết Thần Khí thành `<deep>`. Sim dùng quy tắc `rosterHero`
  hiện có: giữ code và chỉ số đã capture, bỏ các dòng entry bị cắt; chưa phục hồi được hiệu ứng
  thiếu từ dữ liệu đó. Setup để trống các dòng bị cắt hoặc có mã `null` trong profile cũ,
  hiện cảnh báo để chọn lại và không xuất chúng thành dòng roll. Tướng trong lineup có payload battle đầy đủ được ưu tiên.
- Nhãn và mô tả trong dict Setup được Việt hóa bằng `scripts/ygg2-vi.json`; bảng kỹ năng và thông số lấy từ YGG2.
  Khóa profile và mã nội dung được giữ nguyên, kể cả khóa `id_50000038` của Hậu Nghệ.
  Bộ sinh dict báo lỗi nếu xuất hiện chuỗi tiếng Trung chưa dịch. Client YGG2 trong màn battle vẫn có chữ Trung gắn sẵn trong code/asset.
- Các capture tạo ra chỉ dành cho **Chơi**. Không dùng kết quả/operation cũ của VN để
  tuyên bố replay khớp YGG2: lottery, RNG và điều kiện thao tác đã thay đổi giữa hai engine.

## Dựng lại cache và bản sao

Chuẩn bị `env.ygg2` giống runner. Script chỉ lấy entry để đọc thông tin deploy rồi
lưu whitelist cài đặt boot; không lưu payload PHP login hoặc credentials vào mirror.
Bước sinh tên cần cache bundle VN `2.3.1-2_E64067_P63528_C66664` và map `trunk_61543` đã dùng trong repo; pack ngôn ngữ `sea_67321` tải theo nhu cầu.
Tải trước toàn bộ bộ asset battle bằng `mirror.js fetch --ygg2` (gồm các biến thể texture ASTC).
Script nhận lại file đã có trong cache, ghi `files.json`, `missing.json`, `failed.json` và
`unavailable.json`; chạy lại để tiếp tục, thêm `--retry-missing` để thử lại các URL đã trả 404.
Có thể đặt `BATTLE_SIM_MIRROR_CONCURRENCY` từ 1–32 (mặc định 8).
Sau khi mirror xong, dùng `uv run python battle_sim/sandbox --setup --offline` để cấm tải bù
asset/config. File thiếu sẽ trả 404 và ghi vào `misses.log`, không âm thầm tải mạng.
Sandbox chặn kết nối ngoài localhost.

```bash
uv run python battle_sim/scripts/prepare_ygg2.py
node battle_sim/scripts/snapshot.js --ygg2
node battle_sim/scripts/mirror.js fetch --ygg2
node battle_sim/scripts/gen_profile_dict.js weixin_150360 2.3.1-2_E150040_P150040_C150008 trunk_141409 --ygg2
node battle_sim/scripts/copy_pmain_to_ygg2.js
node battle_sim/scripts/check_ygg2_content.js
```

`copy_pmain_to_ygg2.js` nhận `--source <capture Đêm Đỏ>` và `--campaign <capture solo>`.
Mỗi lần chạy tạo UUID mới. Checker ghi báo cáo vào `.tmp/battle_sim_ygg2/content-check.json`;
nếu có dump nghiên cứu VN local, báo cáo kèm phần so sánh config. Refresh client/config
YGG2 mới cần cập nhật version guard và kiểm tra lại tương thích trước.

## Kiểm chứng mirror ngày 06/12/2026

Client 150415: **25.870 file, 1.596.603.713 byte**, index khớp toàn bộ file/size trên đĩa,
`failed.json` rỗng. Mirror gồm toàn bộ `shuzhi/` để có cả khung avatar động của UI battle;
metadata native được dùng để tìm cả font có tên riêng và các đuôi ngoài danh sách đoán.

Host không cung cấp **32 native asset trong `Hero_019_pf4/_q50/`** (biến thể chất lượng
thấp của skin Alice); danh sách cụ thể ở `missing.json`. Không thay chúng bằng dữ liệu giả.
Đã kiểm tra với tải bù tắt và browser chặn request ngoài localhost: pmain solo, guest solo,
cặp Đêm Đỏ, đội đủ các skin cầu vồng mới, profile guest đã khôi phục và profile người dùng
hiện tại đều vào battle tới tick 60, không có asset 404 hoặc request ngoài localhost.
Đây là kiểm tra khởi tạo/UI/asset được dùng trong các trường hợp đó, không bảo đảm mọi
hiệu ứng ở mọi thời điểm của mọi trận đều đã được kích hoạt trong test.
Kết quả local: `.tmp/battle_sim_ygg2/offline-check.json`.

Đối chiếu sức mạnh với capture VN: [Đêm Đỏ 71](YGG2_VN_BLOOD71.md).

## Tướng ngoài roster

Theo lựa chọn của người dùng, attribute của tướng chưa có dữ liệu (như Hậu Nghệ) lấy
**max từng chỉ số của các tướng đã biết trong đội hình đang chọn**, sau khi trừ `selfAttr`
của skin nguồn. Đây là cách tạo tướng mạnh để chơi thử, không phải công thức server.
Đêm Đỏ tách riêng Master/Guest; không lấy sức mạnh của acc kia. Nếu cả đội đều là tướng
chưa biết thì dùng đội hình capture của phía đó, rồi roster cùng acc. Level, đột phá,
cấp skill và `fightCap` vẫn theo cách lấy mẫu cũ. Skin/trang bị được áp sau bước mượn chỉ số.
