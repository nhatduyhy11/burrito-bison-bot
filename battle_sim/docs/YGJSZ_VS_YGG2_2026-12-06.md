# Client ygjsz so với YGG2 — nghiên cứu ngày 06/12/2026

> Kiểm tra lại VN ngày 06/12/2026: đột phá 0–15 và nhánh giác tỉnh/phá cảnh sau 15 đều đã có ở VN. 1.800 dòng phá cảnh của 36 tướng VN khớp hoàn toàn YGG2; không tính hai hệ này là nội dung mới. Code khung Thần Ma cũng tồn tại ở VN. Xem [report đột phá](HE_DOT_PHA_2026-12-06.md) và [report Thần Ma](HE_THAN_MA_2026-12-06.md).


## 1. Kết luận

Đã tải bộ JavaScript `src/`, mã bundle, cấu hình bundle, config game và các script bản vá từ `resen.hxdowt.cn`. So với **YGG2 `/ygkksy2/`, config `weixin_150360`** đã lấy ngày 05/12:

- **Không có tướng mới:** cùng 37 mã tướng, có Hậu Nghệ; không thêm hero sau Hậu Nghệ.
- **Có thêm 6 mã skin bảy màu trong config**, nhưng cả 6 dùng lại model `pf3`. Mô tả và chuỗi action của skill ở **cả 30 cặp sao 1–5 đều giống skill vàng tương ứng** trong chính client này. Chưa có căn cứ gọi đây là 6 skin có artwork/cơ chế mới đã phát hành.
- Client này dùng **nền cũ `weixin145768` + backport/bản vá chọn lọc** mang metadata nguồn `weixin152613`. Không phải toàn bộ client đã nâng lên bản nguồn đó.
- Một số nội dung **YGG2 có nhưng nhánh này thiếu**: Phù Văn, Phiêu Lưu Tổ Đội `TeamAdventure`, bẫy Khinh Độc Chi Đồng, phép Vạn Lôi Thiên Dẫn, đồ cổ Vạn Tượng Thiên Đàn; bộ phó bản tổ đội cũng ít cấu hình hơn.
- Khác biệt nổi bật khác là nhiều **adapter riêng của self-server** trong trang boot: vật liệu/shop, Pháp Bảo/linh thú/VIP, tinh đồ, các mode và xử lý giao thức. Đây là phần tùy biến của nhánh này, không phải bằng chứng một đợt cập nhật official mới.

## 2. Tải được những gì, lấy từ đâu

### Link live và cách chọn đúng bundle

| Thành phần | URL |
|---|---|
| Trang boot | [index_h5_ht.html](https://resen.hxdowt.cn/wechat/web-mobile/index_h5_ht.html) |
| Manifest JS | [manifest.145752.js](https://resen.hxdowt.cn/wechat/web-mobile/manifest.145752.js) |
| Settings | [src/settings.89faa.js](https://resen.hxdowt.cn/wechat/web-mobile/src/settings.89faa.js) |
| Main thực tế | [assets/main/index.308f3fd8adcb.js](https://resen.hxdowt.cn/wechat/web-mobile/assets/main/index.308f3fd8adcb.js) |
| Manifest asset | [ext-res/version_145752.json](https://resen.hxdowt.cn/wechat/web-mobile/ext-res/version_145752.json) |
| Config nền | [config.weixin145768.bin](https://resen.hxdowt.cn/wechat/remoteConfig/config.weixin145768.bin) |
| Preload nền | [preload_config.weixin145768.bin](https://resen.hxdowt.cn/wechat/remoteConfig/preload_config.weixin145768.bin) |

`settings.89faa.js` ghi main `54bdb`, nhưng **trang boot đổi `54bdb` → `308f3fd8adcb`** trước `window.boot()`. Tương tự, `battleSkillRes` được đổi `5f41d` → `81326`. Bộ tải đã áp dụng cả hai thay đổi này.

Main thực tế có SHA-256 `308f3fd8adcb7b74e770118ce3d0fbe5598218648578671617fa9728fcdb19f1`, dài **26.662.945 byte sau giải nén HTTP**.

### Phạm vi bản tải

- **86 bundle**: các file `index.<hash>.js` và `config.<hash>.json`.
- Các file khai báo trong manifest, `src/settings`, `src/assets/extension/…`, script SDK/boot và script bản vá được trang tham chiếu.
- Config/preload game, manifest `ext-res`, startup map cùng đường dẫn policy mở cổng phó bản tổ đội được script tham chiếu.
- Snapshot đợt tải chính: **194 request thành công, khoảng 36,6 MB dữ liệu sau giải nén**. Có 3 đường dẫn 404 là script nằm trong comment HTML: `jquery-3.6.0.min.js`, `jslibs/jquery.2.min.js`, `jslibs/clipboard.min.js`; không phải script bắt buộc của trang đang boot. Request bổ sung tới JSON policy phó bản không hoàn tất trong phiên kiểm tra, nên chưa xác nhận nội dung policy live; script adapter đã được tải đầy đủ.
- Manifest asset dùng để kiểm kê đường dẫn và hash texture/model; bản tải nghiên cứu này tập trung vào mã và cấu hình.

Cache đầy đủ nằm ở `.tmp/ygjsz-research/2026-12-06/`. `download-manifest.json` ghi URL, kích thước, trạng thái HTTP, Last-Modified và SHA-256 cho từng file của đợt tải chính. Các đoạn inline trong HTML được tách ở `boot-inline/`, có chỉ mục `inline-script-index.json`.

## 3. Phân biệt ba mốc version

| Mốc | Giá trị | Ý nghĩa |
|---|---|---|
| Client wrapper | `145752` | Giá trị HTML/manifest và API version trả về |
| Config nền thực sự giải mã | `weixin_145768` | Nguồn config của 507 bảng đã đọc được |
| Metadata bản vá prepend | `sourceClientVer=150948`, `sourceVersion=weixin152613` | Nhãn nguồn của tập dữ liệu backport, do bản vá tự khai báo |
| YGG2 để so sánh | Client `150415`, config `weixin_150360` | Snapshot đã dùng để nghiên cứu Hậu Nghệ và xuất asset trước đó |

Đã tách và đọc JSON `DATA` của bản vá prepend, gồm **20 bảng**. Logic `applyLO` tạo instance mới rồi `overlay` theo khóa của từng bảng; vì vậy bước so sánh áp dụng thay thế nguyên dòng, không tự ghép một vài field vào dòng cũ. Các giá trị `null` được xử lý theo cách bản vá biến chúng thành `undefined`.

Đã giải mã lại **cả hai phía bằng cùng cách trích bảng**, gồm cả store dạng dictionary, tránh nhầm “bảng chưa dump” thành “tính năng mới”. Kết quả: **507 bảng nền ygjsz**, **520 bảng YGG2**, không có lỗi đọc bảng. Registry module nền ygjsz không có tên module mới so với YGG2 và thiếu 93 tên module, có nhóm Rune và TeamAdventure.

## 4. Sáu mã skin bảy màu thêm trong config

| Tướng | Mã skin thêm | Tên config | Model đang dùng |
|---|---|---|---|
| Mạnh Bà | `5000304` | 孟婆炫彩皮 | `Hero_003_pf3` |
| Đông Hoàng Thái Nhất | `5000404` | 东皇太一炫彩皮 | `Hero_004_pf3` |
| Đấu Chiến Thắng Phật / Ngộ Không | `5000804` | 斗战胜佛炫彩皮 | `Hero_008_pf3` |
| Diêm La Vương | `5001304` | 阎罗王炫彩皮 | `Hero_013_pf3` |
| Cửu Linh Nguyên Thánh | `5002304` | 九灵元圣炫彩皮 | `Hero_023_pf3` |
| Di Lặc Phật | `5003204` | 弥勒佛炫彩皮 | `Hero_032_pf3` |

Cả 6 dòng đều có `color=8`, `isShow=0`, `showCondition=[[3,99999]]`. Tên vẫn là dạng “tên tướng + skin rực rỡ”, không phải tên skin mỹ thuật riêng. Mỗi skin có 5 dòng sao và yêu cầu sở hữu 3 skin trước. Các điểm này cho thấy đây là cấu hình đang bị ẩn/giữ chỗ; chưa xác minh server có cho mở hay sử dụng.

### Skill được gán: đầy đủ mốc sao 1–5

**Các hiệu ứng dưới đây là dữ liệu được gán cho mã skin mới, không phải cơ chế độc quyền mới:** so sánh từng sao cho thấy mô tả và danh sách action bằng hệt skill vàng tương ứng của cùng tướng. Chỉ số skin có thể khác vì phẩm bảy màu.

#### Mạnh Bà — Tử Giả Tô Sinh / 死者苏生

Khi cửa bị phá hủy, hồi sinh ngay đầy HP; mỗi trận một lần. Sau hồi sinh giảm sát thương nhận vào:

| Sao | Thời gian bảo vệ | Giảm sát thương |
|---|---:|---:|
| 1 | 3 giây | 10% |
| 2 | 6 giây | 20% |
| 3 | 9 giây | 30% |
| 4 | 12 giây | 40% |
| 5 | 15 giây | 50% |

#### Đông Hoàng Thái Nhất — Mộng Huyễn Vũ Đài / 梦幻舞台

Khi tấn công có **25%** xác suất thả cầu disco lên **3 mục tiêu ngẫu nhiên khác nhau**, gây 3 lần sát thương vùng nhỏ. Có **50%** xác suất đóng băng **1,5 giây**. Hệ số sát thương theo sao 1→5: **90 / 115 / 140 / 165 / 190%** theo mô tả.

#### Ngộ Không — Hầu Tử Hầu Tôn / 猴子猴孙

Khi bạo kích có **30%** xác suất tạo một khỉ con cạnh địch ngẫu nhiên, đánh gậy trong **5 giây**. Sát thương vùng nhỏ mỗi giây theo sao 1→5: **50 / 65 / 80 / 95 / 110% công**.

#### Diêm La Vương — Tử Thần Thông Tập / 死神通缉

Lần đầu xuyên qua tinh anh/boss thì gắn 1 dấu ấn. Mỗi tầng tăng sát thương mục tiêu nhận từ Diêm La; đủ **100 tầng** thì mỗi **10 giây** gây thêm sát thương:

| Sao | Trần tăng sát thương từ Diêm La | Sát thương định kỳ: % công |
|---|---:|---:|
| 1 | 300% | 500% |
| 2 | 400% | 650% |
| 3 | 500% | 800% |
| 4 | 600% | 950% |
| 5 | 700% | 1.100% |

#### Cửu Linh Nguyên Thánh — Lam Sắc Cấm Khu / 蓝色禁区

Khi có mặt tăng sát thương toàn đội; đổi hiệu ứng khiên đột phá 9 thành hàng rào thép và nâng hiệu ứng chảy máu của đột phá 6:

| Sao | Tăng sát thương đội | Thời gian vô địch | Mức nâng chảy máu trong mô tả, không cộng dồn |
|---|---:|---:|---:|
| 1 | 20% | 4 giây | 100% |
| 2 | 22% | 4,5 giây | 120% |
| 3 | 25% | 5,5 giây | 140% |
| 4 | 27% | 6 giây | 160% |
| 5 | 30% | 7 giây | 180% |

#### Di Lặc — Đại Từ Bi Chưởng / 大慈悲掌

Mỗi **15 giây** vỗ tay, từng đòn đánh một địch ngẫu nhiên trong vùng vừa; **50%** xác suất choáng sâu:

| Sao | Số đòn | Sát thương mỗi đòn: % công | Choáng sâu |
|---|---:|---:|---:|
| 1 | 4 | 90% | 1 giây |
| 2 | 4 | 115% | 2 giây |
| 3 | 5 | 140% | 2 giây |
| 4 | 5 | 165% | 2 giây |
| 5 | 5 | 190% | 3 giây |

YGG2 có sẵn các ID skill `8004NN3S000` này nhưng mô tả là “敬请期待” (hãy chờ). Client ygjsz điền mô tả và trỏ sang chuỗi action của nhóm vàng `8004NN2S000`. Phụ lục ghi đủ 30 cặp để kiểm lại.

## 5. Những gì không mới, hoặc đang ít hơn YGG2

| Nhóm | ygjsz sau áp DATA | YGG2 | Nhận xét |
|---|---:|---:|---|
| Tướng | 37 | 37 | Cùng bộ ID |
| Skin tướng + nhân vật chính | 91 | 85 | Chênh 6 mã giữ chỗ nêu trên |
| Bẫy | 18 | 19 | Thiếu `19` — 亵渎之瞳 |
| Phép | 7 | 8 | Thiếu `8` — 万雷天引 |
| Thú cưỡi | 10 | 10 | Không thêm mã |
| Linh thú | 14 | 14 | Không thêm mã |
| Đồ cổ | 51 | 52 | Thiếu `7052` — 万象天坛 |
| Thần Khí | 255 | 255 | Không thêm mã trang bị |
| Skin công trình | 181 | 181 | Không thêm mã |
| Cây tâm linh | 72 | 72 | Không thêm node |
| Minigame | 39 | 39 | Không thêm mã mục chơi |
| Phù Văn `RuneLO` | Không có | 36 | Thiếu cả nhóm module Rune trong registry nền |
| Phiêu Lưu Tổ Đội `TeamAdventureLO` | Không có | 15 | Thiếu cả nhóm module TeamAdventure |
| Cấu hình trận phó bản tổ đội | 65 | 79 | Không gọi số dòng này là số boss độc nhất |
| Cấu hình map phó bản tổ đội | 56 | 123 | Số dòng config |
| Bí cảnh `TeamDungeonSecretLO` | Không có | 13 | Không có bảng/module tương ứng trong nền này |
| Trang bị nhân vật chính | 1.134 | 1.176 | Ít biến thể hơn |

### Hậu Nghệ, Nữ Oa và các skin đã xem trước đó

- Hậu Nghệ và Nữ Oa bảy màu được prepend patch cấp lại data và helper riêng (`buildHouyiHelpers`, `buildNuwaHelpers`). **Mô tả 5 sao của hai skin khớp YGG2**, không thấy tăng hệ số mới từ các dòng này.
- Patch còn mang 10 dòng skill skin máy phát `800605…/800606…`; mô tả cũng **đã có nguyên ở YGG2**.
- `HeroLO.range` của Hậu Nghệ trong nền ygjsz là `Melee`, trong YGG2 là `Ranged`, nhưng đánh thường vẫn có tầm `[0,720]`. Không kết luận Hậu Nghệ thật sự đổi thành tướng cận chiến chỉ từ field phân loại này.
- Skin vàng Nữ Oa nhóm `80041921…` có mô tả buff “tất cả thổ nhân”, còn YGG2 ghi “tất cả triệu hồi của Nữ Oa”. Đây là khác biệt mô tả/phạm vi cần kiểm thực chiến, chưa kết luận thành buff/nerf đã áp dụng trên server.

## 6. Asset có thêm artwork không?

Manifest ygjsz có **15.166 đường dẫn**, YGG2 có **15.317**:

- 2 logical path chỉ có ở ygjsz: `shuzhi/head/half_img_026_pf4.png` và `.astc` — đường dẫn ảnh Quan Âm, không phải một model tướng mới.
- 153 path có ở YGG2 nhưng thiếu ở manifest ygjsz.
- 57 path cùng tên có hash khác nhau.
- **Không có logical path `model/…` mới** so với manifest YGG2. Sáu mã skin bảy màu thêm đều trỏ model cũ `pf3`, các model ấy đã có trong YGG2.

Hash thay đổi là dấu hiệu cần đối chiếu file cụ thể, không tự chứng minh artwork có chất lượng/độ phân giải cao hơn. Vì vậy chưa có bộ sprite mới riêng cho 6 mã skin giữ chỗ để thêm vào editor.

## 7. Các tùy biến client riêng đáng chú ý

Các script dưới đây dùng nhãn `self-server`/`self_hosted` và được nhúng hoặc tham chiếu từ trang boot. Phát hiện này chỉ xác nhận **có mã adapter**, chưa xác nhận từng chức năng server-side đang bật trên tài khoản.

| Nhóm | Nội dung adapter thấy trong source | Dấu vết |
|---|---|---|
| Skin bảy màu | Nữ Oa: helper thổ nhân/đá/Thạch Tôn; Hậu Nghệ: driver trạng thái Xạ Nhật và nhịp bắn | `prepend-patch.js` |
| Phó bản tổ đội | Entry policy, đổi tiền/lệnh chiến tranh trên activity 425, mức khó tùy chỉnh | `p4p5-team-dungeon-*.js` |
| Độ khó phó bản | Policy mã hóa rõ **HP địch ×10**, công/phòng/phần thưởng ×1, chỉ battle type 54/55; có fingerprint kiểm phiên bản | `p4p5-team-dungeon-difficulty-20261114.js` |
| Tinh đồ | Bật tab cũ StarAtlas và adapter thuộc tính | `star-atlas-entry-*.js`, `star-atlas-bootstrap-*.js`, inline 031–033 |
| Cảnh/ngày và đấu đội | Daily scene dùng các factory cũ, các ID skill bổ sung để bảo vệ/quá nhiệt/bắn; entry ba đội và policy rating | Inline 014, 015 |
| Tủ đồ/skin/công trình | Recovery UI, chọn vật liệu/skin, mở rương, nâng sao skin công trình theo policy riêng | Inline 023–029 |
| Hệ Pháp Bảo/linh thú | Adapter cung cấp vật liệu, nuôi/nâng sao/đồ giám, thuộc tính Pháp Bảo và hỗ trợ linh thú trong PVP | Inline 029, 030, 046 |
| Shop/vật liệu/VIP | Adapter cho mảnh linh thú, thú cưỡi, phép, điểm VIP, nghiên cứu phòng, giới hạn bạn bè và bảng tổng hợp VIP | Inline 036, 038–045, 049 |
| Sự kiện và map | Adapter triệu hồi chủ đề/bảo hiểm/rương chọn; khám phá Bát Quái; Đạo Trường | Inline 043, 047, 048 |
| Tương thích/vận hành | Context khi thoát phòng, đồng bộ snapshot kết quả, chat, trường quảng cáo thiếu, khóa màn hình, đấu giá và voucher | Inline 001–013, 021–022; `append-patches.js` |

Chính vì có các adapter này, không lấy trải nghiệm của nhánh self-server làm lịch ra nội dung hoặc cân bằng của server official.

## 8. Cách nghiên cứu và giới hạn

1. Tải script/config bằng HTTP GET, giữ hash/URL, không mở phiên game hoặc gửi thao tác gameplay.
2. Tách prepend JSON DATA, biểu thức Browserify gốc và trailer. Không chạy boot, SDK hoặc các adapter trên trang live.
3. Đọc bảng offline bằng parser trong từng bundle ở VM stub của repo, không chạy entry module. Khi đọc bảng nền ygjsz, dùng hook `applyLO` rỗng để tách riêng dữ liệu nền; sau đó mô phỏng DATA overlay ở bước so sánh.
4. Chuẩn hóa List và field `_name`/`name`, dump cả store dạng dictionary ở cả hai phía, so theo ID.
5. Kiểm từng model/skill của 6 dòng thêm, và cả 30 cặp skill sao với bản vàng. Chưa chạy battle thực tế để kiểm damage hay xác nhận mở khóa.

`table-diff.json` là diff thô theo field. Các khác biệt schema như field vắng mặt so với chuỗi rỗng không tự tính là đổi cơ chế. Bảng đếm trong tài liệu phản ánh config nền + DATA prepend; các record thêm có điều kiện bởi adapter inline, ví dụ daily-scene, được trình bày riêng, không gộp thành tướng/skin official mới.

## 9. Phụ lục — kiểm chứng 30 cặp skill

Mỗi cặp bên dưới bằng nhau ở cả `desc` lẫn mảng `actions`. Mã bảy màu có phần sao `3S`, mã vàng tương ứng `2S`.

| Tướng subtype | Sao | Skill mã bảy màu | Skill vàng được đối chiếu | Tên gốc |
|---|---:|---|---|---|
| 3 | 1 | `80040331000` | `80040321000` | 死者苏生 |
| 3 | 2 | `80040332000` | `80040322000` | 死者苏生 |
| 3 | 3 | `80040333000` | `80040323000` | 死者苏生 |
| 3 | 4 | `80040334000` | `80040324000` | 死者苏生 |
| 3 | 5 | `80040335000` | `80040325000` | 死者苏生 |
| 4 | 1 | `80040431000` | `80040421000` | 梦幻舞台 |
| 4 | 2 | `80040432000` | `80040422000` | 梦幻舞台 |
| 4 | 3 | `80040433000` | `80040423000` | 梦幻舞台 |
| 4 | 4 | `80040434000` | `80040424000` | 梦幻舞台 |
| 4 | 5 | `80040435000` | `80040425000` | 梦幻舞台 |
| 8 | 1 | `80040831000` | `80040821000` | 猴子猴孙 |
| 8 | 2 | `80040832000` | `80040822000` | 猴子猴孙 |
| 8 | 3 | `80040833000` | `80040823000` | 猴子猴孙 |
| 8 | 4 | `80040834000` | `80040824000` | 猴子猴孙 |
| 8 | 5 | `80040835000` | `80040825000` | 猴子猴孙 |
| 13 | 1 | `80041331000` | `80041321000` | 死神通缉 |
| 13 | 2 | `80041332000` | `80041322000` | 死神通缉 |
| 13 | 3 | `80041333000` | `80041323000` | 死神通缉 |
| 13 | 4 | `80041334000` | `80041324000` | 死神通缉 |
| 13 | 5 | `80041335000` | `80041325000` | 死神通缉 |
| 23 | 1 | `80042331000` | `80042321000` | 蓝色禁区 |
| 23 | 2 | `80042332000` | `80042322000` | 蓝色禁区 |
| 23 | 3 | `80042333000` | `80042323000` | 蓝色禁区 |
| 23 | 4 | `80042334000` | `80042324000` | 蓝色禁区 |
| 23 | 5 | `80042335000` | `80042325000` | 蓝色禁区 |
| 32 | 1 | `80043231000` | `80043221000` | 大慈悲掌 |
| 32 | 2 | `80043232000` | `80043222000` | 大慈悲掌 |
| 32 | 3 | `80043233000` | `80043223000` | 大慈悲掌 |
| 32 | 4 | `80043234000` | `80043224000` | 大慈悲掌 |
| 32 | 5 | `80043235000` | `80043225000` | 大慈悲掌 |

## 10. File bàn giao

- Bộ mã tải về giữ nguyên đường dẫn URL trong `raw/wechat/web-mobile/` và `raw/wechat/remoteConfig/`.
- `analysis/table-diff.json`: diff field để nghiên cứu sâu.
- `analysis/validation.json`: số dòng, kết quả 30 cặp skill, đối chiếu module và kiểm hash.
- `analysis/inline-script-index.json` cùng `boot-inline/`: xác định vị trí từng adapter tùy biến.
- Các bảng giải mã đầy đủ giữ tại cache repo `.tmp/ygjsz-research/2026-12-06/`; bản ZIP gồm mã/config gốc và diff, không nhân đôi toàn bộ bảng dump.
