# Sniper V4 24/7 — đánh ít, chạy liên tục

## Kết luận

Dùng **`sniper/SNIPER_V4_247.lua`**: bot **không stop theo TP/SL**, chạy 24/7; lúc không snipe thì `minbet`.

| (700 runs × 50k ticks) | V3 baseline 24/7 | **V4 24/7 hot19** |
|---|---:|---:|
| Median PnL | **−22.0%** | **+0.61%** |
| Profit-rate | 23% | **56%** |
| Median bets | 50 000 | ~1 350 |
| p90 PnL | (chảy máu) | ~+4.4% |

House edge ~1%/stake — càng wager nhiều càng gần kỳ vọng âm. V3 grind thua vì volume.

## Luật V4 24/7

- **SNIPE** khi: deficit nông (&lt;5.5%), higher-low gate ON, không cool
- chance **19.8%**, frac **0.50 × boost 1.7**, cap 50×base / 1.1% balance
- **IDLE** = `minbet` (DiceBot vẫn chạy)
- Cool 45 sau snipe win / 250 sau write-off 10%
- `sessionStopGainPct = 0`, `sessionStopLossPct = 0`

## Biến thể an toàn hơn (lãi tuyệt đối nhỏ hơn)

`v4_247_drip15`: profit-rate ~73%, median ~+0.3%, rất ít bet — tốt nếu ưu tiên không âm, không phải lãi lớn.

## Chạy lại

```bash
python3 -u sniper/src/hillclimb_247.py
```

## Lưu ý

24/7 không tạo edge. Nếu cần chốt lời cứng, bật lại session TP trong config (không phải preset mặc định này).
