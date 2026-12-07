# Hero phẩm đỏ — tên in-game & match skill GAT vs VN

Chuẩn: bản GAT (trunk_66196, tên TW). Tên VN/EN lấy từ bản VN (sea_65553, lang_vi / lang_en) cùng `HeroLO._code`. Cột TQ_vn là phiên âm Hán Việt thủ công của cột TQ (không có trong config).

Match = so sánh toàn bộ row config của 3 skill base (slot 1–3, family id `10<NN>0<slot>*000`) giữa GAT và VN trên 3 bảng `SkillBaseLO` + `SkillDamageLO` + `SkillTargetLO`: bộ id phải giống nhau và mọi field triển khai phải bằng nhau (đã loại trừ field hiển thị `_name/_desc/_detailedDesc/_icon`).

| Name VN | Name (EN) | Name TQ | TQ_vn (Hán Việt) | Match |
|---|---|---|---|---|
| Hanuman | Hanuman | 拳鬼 | Quyền Quỷ | 100% |
| Gai Độc | Spiker | 毒刺 | Độc Thứ | 100% |
| Pháp Sư Sương | Frosthealer | 霜愈法師 | Sương Dự Pháp Sư | 100% |
| Vua Pháp Sư | Archmage | 君王法師 | Quân Vương Pháp Sư | 100% |
| Pháo Loli | Cannon Girl | 蘿莉炮手 | La Lợi Pháo Thủ | 100% |
| Tôn Ngộ Không | Metaman | 孫悟空 | Tôn Ngộ Không | 100% |
| Hiệp Sĩ Sấm Sét | Laserman | 雷射俠 | Lôi Xạ Hiệp | 100% |
| Hắc Lữ Bố | Lu Bu | 鬼關羽 | Quỷ Quan Vũ | 100% |
| Rồng Máy | Pyrogon Mech | 炎龍機甲 | Viêm Long Cơ Giáp | 100% |
| Khổng Lồ Xanh | Blue Giant | 藍巨人 | Lam Cự Nhân | 100% |
| Alice | Mad Alice | 愛瘋絲 | Ái Phong Tư | 100% |
| Thuyền Trưởng U Ám | Ghost Captain | 幽冥船長 | U Minh Thuyền Trường | 100% |
| Thiên Sứ | Archangel | 聖天使 | Thánh Thiên Sứ | 100% |
| Cô Dâu Linh Dị | Bride Wraith | 鬼新娘 | Quỷ Tân Nương | 100% |
| JOKER | JOKER | JOKER | JOKER | 100% |
| Lôi Thần Kiếm Quang | Thundermaster | 光劍雷神 | Quang Kiếm Lôi Thần | 100% |

## Issue

Không có issue skill: 16/16 hero đỏ match 100%. Cụ thể trên 144 tổ hợp (16 hero × 3 slot × 3 bảng): 88 tổ hợp có row ở cả hai bản — bộ id trùng khớp và 0 khác biệt field; 56 tổ hợp không có row ở **cả hai** bản (43 `SkillTargetLO`, 13 `SkillDamageLO` — cơ chế chạy qua row dùng chung) → vẫn là match. `_phases` của mọi slot đều trỏ trong nội bộ family, không có tham chiếu ra ngoài. Màu hero (`_color=6`) trùng nhau ở cả hai bản.

### Khác biệt ngoài phạm vi skill (không ảnh hưởng match)

- **50000001** và **50000013** bị đổi định danh theo khu vực: model GAT `Hero_001`/`Hero_013` vs VN `Hero_001_sea`/`Hero_013_sea` (asset regional có chủ đích). TW 拳鬼 ↔ VN Hanuman; TW 鬼關羽 (Quan Vũ) ↔ VN Hắc Lữ Bố (Lữ Bố) — khác cả nhân vật, không chỉ tên. Skill vẫn match 100%.
- Tên EN là bản localization riêng (Metaman, Spiker…), JOKER giữ nguyên cả 3 ngôn ngữ.

---

Script: `.tmp-scratch/hero-red-compare.js` → `.tmp-scratch/hero-red-compare.json` (GAT vs VN). Nguồn config GAT: `config.66196.bin` và `lang_tw`, cache `.tmp/battle_sim_gat/config/<configVersion>/`. Nguồn VN của lần đối chiếu này: `.tmp/battle_sim/config/sea_65553/config.bin`, `lang_vi` và `lang_en`.

Danh sách nguồn đang sử dụng: [Game versions](versions/GAME_VERSIONS.md). Đối chiếu nội dung YGG2 hiện tại: [YGG2 so với VN](../battle_sim/docs/YGG2_VS_VN_2026-12-05.md).
