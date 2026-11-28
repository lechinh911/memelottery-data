"""
Profit round 2: make session TP actually hit; maximize locked gains.
"""

from __future__ import annotations

import json
from pathlib import Path

from simulate import Config, Tier, run_batch


def score(s: dict) -> float:
    # Reward locked TP hits + strong median; allow more bets than pure EFF
    return float(
        s["median_pnl_pct"] * 6.0
        + s["mean_pnl_pct"] * 2.0
        + s["p90_pnl_pct"] * 0.8
        + s["profit_rate"] * 25.0
        + s["gain_stop_rate"] * 55.0
        + s["median_efficiency"] * 80.0
        - s["ruin_rate"] * 120.0
        - abs(min(0.0, s["p10_pnl_pct"])) * 0.8
        - max(0.0, s["median_bets"] - 2500) * 0.006
    )


def make(**kw) -> Config:
    name = kw.pop("name")
    chance = kw.pop("chance")
    frac = kw.pop("frac")
    max_x = kw.pop("max_x")
    up_to = kw.pop("up_to", 0.06)
    tiers = (Tier(up_to, chance, frac, max_x), Tier(9.99, 49.5, 0.0, 1))
    return Config(
        name=name,
        base_divisor=kw.pop("base_div", 2800),
        write_off_pct=kw.pop("write_off", 0.10),
        max_stake_pct=kw.pop("max_stake", 0.012),
        tiers=tiers,
        hl_confirm_x=kw.pop("hl_x", 10),
        hl_boost_frac=kw.pop("boost", 1.75),
        hl_default_open=True,
        skip_when_gate_closed=True,
        skip_when_flat=kw.pop("skip_flat", True),
        skip_deep_tier=True,
        probe_every=kw.pop("probe", 35),
        probe_stake_mult=0.5,
        cool_after_hit=kw.pop("cool_hit", 35),
        cool_after_writeoff=kw.pop("cool_wo", 200),
        session_stop_gain_pct=kw.pop("tp", 0.12),
        session_stop_loss_pct=kw.pop("sl", 0.18),
        bankroll_kelly_cap=kw.pop("kelly", True),
    )


CANDIDATES = [
    Config(name="v3_baseline_24_7"),
    make(name="v4_eff_b_ref", chance=19.8, frac=0.30, max_x=32, up_to=0.045, base_div=5000, max_stake=0.0055, cool_hit=150, cool_wo=400, tp=0.22, sl=0.18, boost=1.5, write_off=0.08, probe=80, hl_x=15),
    # Achievable TP band 6-15%
    make(name="v4x_tp08_c15", chance=14.85, frac=0.48, max_x=55, tp=0.08, sl=0.15, cool_hit=25, base_div=2600, max_stake=0.013),
    make(name="v4x_tp10_c15", chance=14.85, frac=0.50, max_x=60, tp=0.10, sl=0.16, cool_hit=30, base_div=2500, max_stake=0.014),
    make(name="v4x_tp12_c15", chance=14.85, frac=0.52, max_x=65, tp=0.12, sl=0.18, cool_hit=30, base_div=2400, max_stake=0.015),
    make(name="v4x_tp08_c10", chance=9.9, frac=0.50, max_x=70, tp=0.08, sl=0.16, cool_hit=20, base_div=2400, max_stake=0.015, kelly=False, boost=1.9, hl_x=8),
    make(name="v4x_tp12_c10", chance=9.9, frac=0.55, max_x=80, tp=0.12, sl=0.18, cool_hit=22, base_div=2300, max_stake=0.016, kelly=False, boost=2.0, hl_x=8),
    make(name="v4x_tp15_c10", chance=9.9, frac=0.55, max_x=80, tp=0.15, sl=0.20, cool_hit=25, base_div=2300, max_stake=0.016, kelly=False, boost=2.0, hl_x=8),
    make(name="v4x_tp10_c20", chance=19.8, frac=0.50, max_x=55, tp=0.10, sl=0.15, cool_hit=35, base_div=2800, max_stake=0.012, boost=1.7),
    make(name="v4x_tp12_c20", chance=19.8, frac=0.55, max_x=55, tp=0.12, sl=0.16, cool_hit=30, base_div=2600, max_stake=0.013, boost=1.8),
    make(name="v4x_drip_tp08", chance=14.85, frac=0.45, max_x=50, tp=0.08, sl=0.14, cool_hit=40, skip_flat=False, probe=0, base_div=3000, max_stake=0.01),
    make(name="v4x_drip_tp10", chance=14.85, frac=0.48, max_x=55, tp=0.10, sl=0.15, cool_hit=35, skip_flat=False, probe=0, base_div=2800, max_stake=0.012),
    make(name="v4x_aggressive_lock", chance=14.85, frac=0.55, max_x=70, tp=0.10, sl=0.12, cool_hit=18, base_div=2200, max_stake=0.018, kelly=False, boost=1.9, hl_x=8, write_off=0.11),
    make(name="v4x_compound_small", chance=19.8, frac=0.40, max_x=40, tp=0.06, sl=0.12, cool_hit=50, base_div=3500, max_stake=0.009, boost=1.55, write_off=0.08),
    make(name="v4x_hot_lock", chance=14.85, frac=0.55, max_x=65, tp=0.12, sl=0.15, cool_hit=20, base_div=2400, max_stake=0.015, boost=1.85, hl_x=9),
    make(name="v4x_wide_tp10", chance=14.85, frac=0.50, max_x=60, up_to=0.08, tp=0.10, sl=0.16, cool_hit=28, base_div=2500, max_stake=0.014, boost=1.8),
    make(name="v4x_sniper_hot_tp08", chance=19.8, frac=0.55, max_x=55, tp=0.08, sl=0.14, cool_hit=25, base_div=2600, max_stake=0.013, boost=1.8, write_off=0.11),
]


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "results"
    rows = []
    for i, c in enumerate(CANDIDATES):
        # Longer window so TP/SL can resolve
        s = run_batch(c, n_runs=220, max_ticks=40_000, seed=33 + i)
        s["profit_score"] = score(s)
        rows.append(s)
        print(
            f"[{i+1:02d}] {s['name'][:28]:28s} med={s['median_pnl_pct']:7.2f}% "
            f"mean={s['mean_pnl_pct']:7.2f}% profit={s['profit_rate']*100:5.1f}% "
            f"TP={s['gain_stop_rate']*100:5.1f}% bets={s['median_bets']:6.0f} "
            f"p10={s['p10_pnl_pct']:7.2f}% ps={s['profit_score']:7.2f}"
        )

    rows.sort(key=lambda x: x["profit_score"], reverse=True)
    top = rows[:6]
    print("\nCONFIRM top6 @ 800 runs")
    name_to = {c.name: c for c in CANDIDATES}
    conf = []
    for s in top:
        r = run_batch(name_to[s["name"]], n_runs=800, max_ticks=40_000, seed=202)
        r["profit_score"] = score(r)
        conf.append(r)
        print(
            f"OK {r['name'][:28]:28s} med={r['median_pnl_pct']:7.2f}% "
            f"mean={r['mean_pnl_pct']:7.2f}% profit={r['profit_rate']*100:5.1f}% "
            f"TP={r['gain_stop_rate']*100:5.1f}% bets={r['median_bets']:6.0f} "
            f"p90={r['p90_pnl_pct']:7.2f}% ps={r['profit_score']:7.2f}"
        )
    conf.sort(key=lambda x: x["profit_score"], reverse=True)
    payload = {"confirm": conf, "stage1": rows, "winner": conf[0]["name"], "winner_stats": conf[0]}
    path = out / "hillclimb_profit2.json"
    path.write_text(json.dumps(payload, indent=2))
    print("\nWINNER", payload["winner"])
    print(json.dumps(payload["winner_stats"], indent=2))


if __name__ == "__main__":
    main()
