# Sniper V3 → V4 EFF: đánh ít mà hiệu quả

## Kết luận ngắn

**V3 chạy 24/7 đang tự đốt bankroll vì volume.**  
Winner nghiên cứu: **V4 EFF** (`v4_eff_b`) — chỉ snipe khi higher-low gate ON + deficit nông, còn lại idle `minbet`, có session TP/SL.

| Metric (median / window 12k ticks, n=250–800) | V3 24/7 | V4 EFF |
|---|---:|---:|
| Số bet | ~12 000 | ~210 |
| Median PnL | ~−4.8% | ~+0.05% |
| Efficiency (PnL / wagered) | ~−1.1% | ~+1.3% |
| Profit-rate (end > start) | ~36% | ~53% |
| Ruin-rate (|DD|≥50%) | ~0%* | ~0% |

\*V3 chưa ruin 50% trong cửa sổ ngắn nhưng **chảy máu chắc** theo house edge.

## Sự thật toán học (không đổi được)

Với `houseEdge = 1%`, mỗi đơn vị stake có EV ≈ **−1%**, mọi `chance`:

| chance | net payout | EV / 1 stake |
|-------:|-----------:|-------------:|
| 9.9% | ~9.00× | ≈ −1% |
| 19.8% | ~4.00× | ≈ −1% |
| 33% | ~2.00× | ≈ −1% |
| 49.5% | ~1.00× | ≈ −1% |

Đổi chance chỉ đổi **winrate hiển thị** và variance, **không tạo edge**.  
Martingale / recovery / higher-low gate **không nhớ** kết quả dice — chúng chỉ reshape exposure.

Vì vậy “tăng winrate & lợi nhuận” đúng nghĩa chỉ có thể là:

1. **Giảm tổng volume** đã cược (ít đốt edge)
2. **Chỉ bắn** khi cấu trúc phục hồi nông + gate ON
3. **Chốt session** (TP/SL) thay vì grind vô hạn
4. **Bỏ deep chase** (tier sâu / write-off → cool)

## V3 baseline — lỗ ở đâu?

1. Bet liên tục kể cả khi gate OFF / flat → volume khổng lồ.
2. Tier 1 chance 9.9% → WR thấp, stake recovery lớn → variance cao.
3. Không session stop → càng chạy lâu càng gần kỳ vọng âm.
4. Higher-low gate tốt về ý tưởng nhưng khi OFF vẫn bet base → vẫn đốt.

## V4 EFF — luật chơi

File: [`sniper/SNIPER_V4_EFF.lua`](../sniper/SNIPER_V4_EFF.lua)

- **SNIPE** chỉ khi: `deficit > 0`, `deficit% < 4.5%`, gate higher-low **ON**, không cool-down.
- Stake snipe: `base + deficit * 0.30 * 1.5 / netPayout(19.8)`, cap `32×base` và `0.55%` balance.
- **IDLE**: `nextbet = minbet` (DiceBot không idle thật được).
- Probe mỗi 80 tick idle: `0.35×base` (giữ pivot).
- Sau snipe win: cool 150; sau write-off: cool 400.
- Session **TP +22%** / **SL −18%** → `stop()`.
- Write-off sớm hơn: 8% HWM (vs 12%).

## Cách đọc “winrate”

- WR bet-level của V4 ~20% vì chance snipe 19.8% — **không phải mục tiêu tối đa hóa**.
- Mục tiêu là **efficiency** và **profit-rate session**, không phải WR từng roll.
- Nếu muốn WR cao hơn: tăng `chance` → payout thấp hơn, recovery yếu hơn; đã thử `v4_eff_c` (33%) → kém hơn vì ít lực phục hồi.

## Chạy lại nghiên cứu

```bash
python3 -u sniper/src/simulate.py
python3 -u sniper/src/hillclimb_eff.py
```

Kết quả: `sniper/results/efficiency_comparison.json`, `sniper/results/hillclimb_eff.json`.

## Khuyến nghị vận hành

1. Paste `SNIPER_V4_EFF.lua` vào DiceBot.
2. Chạy **theo session** (để bot tự `stop` ở TP/SL), không bật 24/7 vô hạn.
3. Restart session mới sau TP; sau SL nghỉ / giảm bankroll risk.
4. Đừng tối ưu theo WR trên UI — tối ưu theo **P/L session / số bet**.
