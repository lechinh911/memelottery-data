"""
24/7 hillclimb: NO session TP/SL. Bot never stop() for gain/loss.
Optimize long-window median growth + survival while staying selective.
"""

from __future__ import annotations

import json
from pathlib import Path

from simulate import Config, Tier, run_batch


def score(s: dict) -> float:
    # 24/7: median growth + profit rate matter; volume still burns edge
    return float(
        s["median_pnl_pct"] * 5.0
        + s["mean_pnl_pct"] * 1.5
        + s["median_log_growth"] * 80.0
        + s["profit_rate"] * 30.0
        + s["median_efficiency"] * 120.0
        - s["ruin_rate"] * 100.0
        - abs(min(0.0, s["p10_pnl_pct"])) * 0.9
        - s["p90_dd_pct"] * 0.15
        - max(0.0, s["median_bets"] - 800) * 0.004
    )


def make(name: str, **kw) -> Config:
    chance = kw.pop("chance")
    frac = kw.pop("frac")
    max_x = kw.pop("max_x")
    up_to = kw.pop("up_to", 0.055)
    t2 = kw.pop("t2", None)
    if t2:
        tiers = (Tier(up_to, chance, frac, max_x), t2, Tier(9.99, 49.5, 0.0, 1))
    else:
        tiers = (Tier(up_to, chance, frac, max_x), Tier(9.99, 49.5, 0.0, 1))
    return Config(
        name=name,
        base_divisor=kw.pop("base_div", 3000),
        write_off_pct=kw.pop("write_off", 0.09),
        max_stake_pct=kw.pop("max_stake", 0.01),
        tiers=tiers,
        hl_confirm_x=kw.pop("hl_x", 12),
        hl_boost_frac=kw.pop("boost", 1.7),
        hl_default_open=True,
        skip_when_gate_closed=True,
        skip_when_flat=kw.pop("skip_flat", True),
        skip_deep_tier=True,
        probe_every=kw.pop("probe", 40),
        probe_stake_mult=kw.pop("probe_mult", 0.4),
        cool_after_hit=kw.pop("cool_hit", 40),
        cool_after_writeoff=kw.pop("cool_wo", 250),
        session_stop_gain_pct=0.0,  # 24/7
        session_stop_loss_pct=0.0,  # 24/7
        bankroll_kelly_cap=kw.pop("kelly", True),
    )


CANDIDATES = [
    Config(name="v3_baseline_24_7"),
    make("v4_eff_b_247", chance=19.8, frac=0.30, max_x=32, up_to=0.045, base_div=5000, max_stake=0.0055, cool_hit=150, cool_wo=400, boost=1.5, write_off=0.08, probe=80, hl_x=15),
    make("v4_247_hot19", chance=19.8, frac=0.50, max_x=50, base_div=3200, max_stake=0.011, cool_hit=45, boost=1.7, write_off=0.10),
    make("v4_247_hot15", chance=14.85, frac=0.48, max_x=55, base_div=3000, max_stake=0.012, cool_hit=35, boost=1.75),
    make("v4_247_hot15_wide", chance=14.85, frac=0.50, max_x=60, up_to=0.07, base_div=2800, max_stake=0.013, cool_hit=30, boost=1.8, hl_x=10),
    make("v4_247_jack10", chance=9.9, frac=0.45, max_x=65, base_div=3000, max_stake=0.012, cool_hit=35, boost=1.8, kelly=False, hl_x=10),
    make("v4_247_drip15", chance=14.85, frac=0.45, max_x=50, base_div=3500, max_stake=0.01, cool_hit=60, skip_flat=False, probe=0, boost=1.65),
    make("v4_247_drip19", chance=19.8, frac=0.42, max_x=45, base_div=3800, max_stake=0.009, cool_hit=70, skip_flat=False, probe=0, boost=1.6, write_off=0.08),
    make("v4_247_sniper_hot", chance=19.8, frac=0.55, max_x=55, base_div=2800, max_stake=0.012, cool_hit=30, boost=1.8, write_off=0.11),
    make("v4_247_mid_safe", chance=19.8, frac=0.38, max_x=40, base_div=4200, max_stake=0.008, cool_hit=80, boost=1.55, write_off=0.08),
    make("v4_247_two_tier", chance=14.85, frac=0.45, max_x=50, up_to=0.04, base_div=3200, max_stake=0.011, cool_hit=40, boost=1.7, t2=Tier(0.08, 24.75, 0.18, 28)),
    make("v4_247_fast15", chance=14.85, frac=0.52, max_x=60, base_div=2600, max_stake=0.014, cool_hit=22, cool_wo=180, boost=1.85, hl_x=9),
    make("v4_247_let_compound", chance=14.85, frac=0.48, max_x=55, base_div=3000, max_stake=0.012, cool_hit=50, boost=1.7, write_off=0.12),
    make("v4_247_tight_wo", chance=14.85, frac=0.50, max_x=55, base_div=3000, max_stake=0.011, cool_hit=40, write_off=0.07, boost=1.7),
    make("v4_247_balanced", chance=19.8, frac=0.45, max_x=48, base_div=3400, max_stake=0.01, cool_hit=55, boost=1.65, write_off=0.09),
    make("v4_247_aggressive", chance=14.85, frac=0.55, max_x=70, base_div=2500, max_stake=0.015, cool_hit=25, boost=1.9, kelly=False, hl_x=8, write_off=0.11),
    make("v4_247_drip_light", chance=19.8, frac=0.40, max_x=40, base_div=4000, max_stake=0.008, cool_hit=100, skip_flat=False, probe=0, boost=1.5, write_off=0.08),
    make("v4_247_wide_snipe", chance=19.8, frac=0.48, max_x=52, up_to=0.08, base_div=3000, max_stake=0.011, cool_hit=40, boost=1.7),
]


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "results"
    out.mkdir(parents=True, exist_ok=True)

    stage1 = []
    print(f"24/7 candidates: {len(CANDIDATES)} | window=30k ticks")
    for i, c in enumerate(CANDIDATES):
        s = run_batch(c, n_runs=200, max_ticks=30_000, seed=41 + i)
        s["profit_score"] = score(s)
        stage1.append(s)
        print(
            f"[{i+1:02d}] {s['name'][:28]:28s} med={s['median_pnl_pct']:7.2f}% "
            f"mean={s['mean_pnl_pct']:7.2f}% profit={s['profit_rate']*100:5.1f}% "
            f"bets={s['median_bets']:6.0f} p10={s['p10_pnl_pct']:6.2f}% "
            f"eff={s['median_efficiency']*100:6.2f}% ps={s['profit_score']:7.2f}"
        )

    stage1.sort(key=lambda x: x["profit_score"], reverse=True)
    top = stage1[:7]
    print("\nCONFIRM top7 @ 700 runs x 50k ticks")
    name_to = {c.name: c for c in CANDIDATES}
    conf = []
    for s in top:
        r = run_batch(name_to[s["name"]], n_runs=700, max_ticks=50_000, seed=303)
        r["profit_score"] = score(r)
        conf.append(r)
        print(
            f"OK {r['name'][:28]:28s} med={r['median_pnl_pct']:7.2f}% "
            f"mean={r['mean_pnl_pct']:7.2f}% profit={r['profit_rate']*100:5.1f}% "
            f"bets={r['median_bets']:6.0f} p90={r['p90_pnl_pct']:7.2f}% "
            f"dd90={r['p90_dd_pct']:5.1f}% ps={r['profit_score']:7.2f}"
        )

    conf.sort(key=lambda x: x["profit_score"], reverse=True)
    # also confirm baseline for comparison
    base = run_batch(name_to["v3_baseline_24_7"], n_runs=700, max_ticks=50_000, seed=303)
    base["profit_score"] = score(base)

    payload = {
        "mode": "24/7 no session TP/SL",
        "confirm": conf,
        "baseline_confirm": base,
        "stage1": stage1,
        "winner": conf[0]["name"],
        "winner_stats": conf[0],
    }
    path = out / "hillclimb_247.json"
    path.write_text(json.dumps(payload, indent=2))
    print("\nWINNER:", payload["winner"])
    print("BASELINE med=", round(base["median_pnl_pct"], 3), "profit=", round(base["profit_rate"] * 100, 1))
    print(json.dumps(payload["winner_stats"], indent=2))


if __name__ == "__main__":
    main()
