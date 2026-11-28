# memelottery-data

## Sniper V4 EFF (DiceBot)

Nghiên cứu tối ưu **Sniper V3** theo hướng **đánh ít mà hiệu quả**.

- Script dùng: [`sniper/SNIPER_V4_EFF.lua`](sniper/SNIPER_V4_EFF.lua)
- Báo cáo: [`research/SNIPER_FINDINGS.md`](research/SNIPER_FINDINGS.md)

### Kết quả chính

V3 24/7: ~12k bet/window, median PnL ~−4.8%.  
**V4 EFF**: ~210 bet/window, median PnL ~+0.05%, efficiency tốt hơn rõ, profit-rate ~53%.

House edge ~1%/stake — không tạo edge bằng cách đổi chance. Hiệu quả đến từ **giảm volume + chỉ snipe setup mạnh + chốt session**.

```bash
python3 -u sniper/src/simulate.py
python3 -u sniper/src/hillclimb_eff.py
```
