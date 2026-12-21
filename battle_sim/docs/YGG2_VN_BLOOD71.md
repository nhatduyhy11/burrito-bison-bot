# Đối chiếu YGG2 và replay VN — Đêm Đỏ ải 71

Kiểm tra ngày 06/12/2026, theo yêu cầu dùng cùng đội hình ở cả hai phía.

## Đầu vào được giữ nguyên

Nguồn là capture VN `events-pmain-20261119.jsonl`, UUID/seed
`6afeadd71d68f9a060148af9`, battleType 47, level 1071.
Giữ nguyên toàn bộ `playerInfos`, `leaderId`, đội hình 3 + 3, tướng hỗ trợ,
attribute, skill, trang bị, công trình, bẫy, linh thú, phép và 62 operation.
Không áp profile tùy chỉnh, không thêm Hậu Nghệ hoặc đổi skin trong phép so này.

| Thành phần | VN | YGG2 |
| --- | --- | --- |
| Engine | `2.3.1-2_E64067_P63528_C64067` | `2.3.1-2_E150040_P150040_C150008` |
| Config | `sea_66328` | `weixin_150360` |
| Map version | `trunk_61543` | `trunk_141409` |
| Map | `zd_xxhigh_001` | `zd_17_001` |

Hai map đều 32 × 40 ô, mỗi ô 46 × 46. Các lớp logic `grids`, `build`, `bed`,
`gate`, `born`, `bornPlayer` giống hệt nhau; các lớp hình ảnh khác nhau.
Dòng `TeamExpandLO 1071` cũng giống hoàn toàn giữa hai config đang chạy.

## Kết quả

| Chỉ số | Replay VN | Sim YGG2 |
| --- | ---: | ---: |
| Kết quả | Thua, `GroupAllDead_0` | Thua, `GroupAllDead_0` |
| Tick kết thúc | 1280 | 1276 |
| Thời gian | 128,0s | 127,6s |
| Hạ quái | 21 | 23 |
| `totalOutput[1]` | 370209609573325 | 402552643417130 |
| `totalOutput[31]` | 829979 | 792324 |
| Operation đã xử lý | 62 | 61 |
| Operation lỗi | 0 | 0 |

**Replay VN khớp capture thật cả Tier 1 và Tier 2**, gồm thời gian kết thúc,
kill count, totalOutput và 234 spawn trong wave schedule. Đây là bước kiểm chứng
mẫu VN trước khi dùng làm đối chứng.

YGG2 có `totalOutput[1]` cao hơn **8,7364%**, kết thúc sớm hơn **0,4s**.
Operation cuối của VN nằm ở tick 1278, sau thời điểm trận YGG2 đã kết thúc,
nên không được chạy ở phía YGG2. Toàn bộ thao tác tới trước khi YGG2 kết thúc
đều hợp lệ. Hai lần chạy không ghi nhận lỗi engine.

Phép so này không cho thấy việc copy làm giảm attribute hoặc giảm sát thương rõ rệt.
Nó chỉ kiểm chứng đội hình/capture ngày 19/11 trên ải 71; không khẳng định profile
tùy chỉnh hiện tại hoặc trạng thái acc VN hiện tại có sức mạnh tương đương.
Bản Đêm Đỏ dùng số liệu ngày 19/11, còn capture campaign pmain ngày 26/11 đã có
một số chỉ số cao hơn. Tướng ngoài roster như Hậu Nghệ vẫn dùng quy tắc mượn chỉ số
của sim, không phải dữ liệu do server VN tính cho tướng đó.

## Chạy lại

Từ gốc repo:

```bash
node battle_sim/replay.js .tmp/battle_research/events-pmain-20261119.jsonl 6afeadd71d68f9a060148af9 -v
node battle_sim/replay.js .tmp/battle_sim_ygg2/comparisons/blood71-ygg2-original-ops.jsonl -v
```

Lệnh YGG2 trả mismatch so với kết quả VN lưu trong file, đúng như chênh lệch ở trên;
đây là replay đối chiếu engine, không phải tuyên bố hai engine khớp bit-for-bit.
Báo cáo chi tiết gồm mẫu thống kê theo 10s và từng operation nằm ở
`.tmp/battle_sim_ygg2/blood71-vn-ygg2-comparison.json`.
