# minigame tower

Bot và công cụ standalone cho mini game TowerGame "Xây Nhà Mơ Ước" trong event, tách khỏi scope autobot
(`tools/hauntedroom`). Không import gì từ autobot; chỉ dùng chung `pyproject.toml` / `uv`
của repo, và ghi output vào `.tmp/minigame/`.

| Đường dẫn | Việc |
|---|---|
| `capture/minigame.py` | Capture thụ động khi người chơi tự chơi: frame, input chuột, component cc trên màn hình, message socket (`battle-hook.js` là bản copy từ `scripts/capture/`) |
| `tower-cv/tower_cv.py` | TowerGame "Xây Nhà Mơ Ước", nhánh A: OpenCV + click chuột thật. Kỷ lục 554 tầng (pdd, 2026-12-01) |
| `tower-cv/templates/` | Template cắt ở viewport 640×703 |
| `docs/` | Review cơ chế game và hướng làm |

```powershell
uv run python mini-script/capture/minigame.py --profile .tmp/pdd
```

```powershell
uv run python mini-script/tower-cv/tower_cv.py --profile .tmp/pdd --games 1 --latency 15
```

Điểm chỉ được gửi khi ván kết thúc. Bot chưa có cờ dừng, nên kill giữa ván sẽ mất điểm.
