# Nguồn game và phiên bản đang sử dụng

Cập nhật: **06/12/2026**. Tài liệu này chỉ liệt kê các nguồn hiện dùng cho bot và nghiên cứu nội dung.

## Nguồn hiện tại

| Nguồn | Điểm vào / host | Snapshot đã xác minh | Vai trò |
|---|---|---|---|
| VN — Haunted Room | `hauntedroomvnh5.joynetgame.com`, CDN `mg-sea-cdnres.bighost.games/sea` | Client `66936`, main `accf8`, config `sea_67321` | Baseline chính để xác định nội dung đã có ở VN |
| GAT/TW — Haunted Heroes | `hauntheroesweb.acenetgame.com` | Mirror `65985`, config `trunk_66196` | Kiểm thử rebrand và đối chiếu skill GAT/VN; snapshot lịch sử của GAT |
| YGG2 | `sy.betainc.store/ygkksy2/index.php` | Client `150415`, main `e5ee0`, config `weixin_150360` | Server người chơi đang dùng, baseline so với VN |
| ygjsz | `resen.hxdowt.cn` | Config `weixin145768`, có prepend patch | Nguồn bundle/src mới được tải để so với YGG2 |

Các số version thuộc từng nhánh phát hành, không thể dùng độ lớn số để kết luận nhánh nào nhiều nội dung hơn. Phải so theo mã nội dung, trường cơ chế, cấu hình hiệu lực sau patch và mức độ đã mở trong game.

## Cùng engine, khác tên và giao diện

Đây là game H5 tower defense dùng Cocos. Các bản khu vực có thể đổi tên, art và localization của cùng mã tướng. Nên ghép bằng `HeroLO.code/subType`, mã skill và trường thực thi, thay vì chỉ tên nhân vật hoặc hình ảnh.

Tên Trung **妖怪金手指** tương ứng cách viết tắt `ygjsz`. Tên page hoặc host của một kênh phân phối không tự chứng minh tính chính thức của server đó. Tài liệu đối chiếu dùng hostname và snapshot cụ thể để phân biệt nguồn.

## Quy tắc so sánh nội dung

- Baseline VN hiện tại của nghiên cứu là `sea_67321`; báo cáo GAT cũ ghi rõ snapshot riêng.
- Đột phá 0–15 và giác tỉnh/phá cảnh sau đột phá 15 **đã có ở VN**. Không liệt kê chúng là hệ mới riêng của YGG2/ygjsz.
- YGG2 có 37 tướng, VN có 36 trong snapshot đang so; phần thêm ở hai bảng đột phá là dữ liệu của Hậu Nghệ.
- Tên mở khóa hoặc API còn trong bundle chưa chứng minh có nội dung chơi được. Thần Ma hiện chỉ thấy code khung, không có roster race 5 trong cả ba nguồn VN/YGG2/ygjsz đã kiểm tra.
- Khi đọc config phải hỗ trợ cả object store và dictionary `store.foreach`; dump thiếu một bảng không phải bằng chứng game không có tính năng.

## Runner

`--ygkksy` là tên cờ hiện tại để mở **YGG2**, URL mặc định `/ygkksy2/index.php`. Cấu hình xác thực được đọc từ `env.ygkksy` hoặc biến môi trường; không lưu giá trị bí mật trong tài liệu. Profile riêng là `.tmp/ygkksy-profile`. Xem [hướng dẫn runner](../README.md).

## Report chi tiết

- [YGG2 so với VN và bộ skill Hậu Nghệ](../../battle_sim/docs/YGG2_VS_VN_2026-12-05.md).
- [ygjsz so với YGG2](../../battle_sim/docs/YGJSZ_VS_YGG2_2026-12-06.md).
- [Đột phá và phá cảnh, có đối chiếu VN](../../battle_sim/docs/HE_DOT_PHA_2026-12-06.md).
- [Thần Ma và các tên dễ nhầm](../../battle_sim/docs/HE_THAN_MA_2026-12-06.md).
- [Tên tướng và đối chiếu skill GAT/VN](../hero-red-name-skill-match.md).
