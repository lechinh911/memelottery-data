# memelottery-data

## Sniper V4 24/7 (DiceBot)

Bot chạy liên tục, **không session TP/SL**. Chỉ snipe khi setup mạnh; còn lại `minbet`.

- **Script:** [`sniper/SNIPER_V4_247.lua`](sniper/SNIPER_V4_247.lua)
- Báo cáo: [`research/SNIPER_FINDINGS.md`](research/SNIPER_FINDINGS.md)

### Kết quả (50k ticks)

| | V3 24/7 grind | V4 24/7 |
|---|---:|---:|
| Median PnL | −22% | **+0.6%** |
| Profit-rate | 23% | **56%** |
| Bets | 50k | ~1.3k |

```bash
python3 -u sniper/src/hillclimb_247.py
```
