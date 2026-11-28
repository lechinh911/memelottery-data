"""
Hillclimb for higher SESSION profit while staying selective (not 24/7 grind).
"""

from __future__ import annotations

import json
from pathlib import Path

from simulate import Config, Tier, run_batch


def profit_score(s: dict) -> float:
    return float(
        s["median_pnl_pct"] * 5.0
        + s["p90_pnl_pct"] * 1.2
        + s["mean_pnl_pct"] * 1.5
        + s["profit_rate"] * 35.0
        + s["gain_stop_rate"] * 30.0
        + s["median_efficiency"] * 150.0
        - s["ruin_rate"] * 100.0
        - abs(min(0.0, s["p10_pnl_pct"])) * 1.0
        - s["p90_dd_pct"] * 0.2
        - max(0.0, s["median_bets"] - 1500) * 0.008
    )


def cfg(
    name: str,
    *,
    chance: float,
    frac: float,
    max_x: float,
    up_to: float = 0.055,
    base_div: float = 3000,
    max_stake: float = 0.01,
    cool_hit: int = 40,
    cool_wo: int = 220,
    tp: float = 0.45,
    sl: float = 0.22,
    skip_flat: bool = True,
    boost: float = 1.7,
    write_off: float = 0.10,
    probe: int = 40,
    hl_x: float = 12,
    kelly: bool = True,
    tier2: Tier | None = None,
) -> Config:
    tiers = (Tier(up_to, chance, frac, max_x),)
    if tier2 is not None:
        tiers = (tiers[0], tier2, Tier(9.99, 49.5, 0.0, 1))
    else:
        tiers = (tiers[0], Tier(9.99, 49.5, 0.0, 1))
    return Config(
        name=name,
        base_divisor=base_div,
        write_off_pct=write_off,
        max_stake_pct=max_stake,
        tiers=tiers,
        hl_confirm_x=hl_x,
        hl_boost_frac=boost,
        hl_default_open=True,
        skip_when_gate_closed=True,
        skip_when_flat=skip_flat,
        skip_deep_tier=True,
        probe_every=probe,
        probe_stake_mult=0.45,
        cool_after_hit=cool_hit,
        cool_after_writeoff=cool_wo,
        session_stop_gain_pct=tp,
        session_stop_loss_pct=sl,
        bankroll_kelly_cap=kelly,
    )


CANDIDATES: list[Config] = [
    Config(name="v3_baseline_24_7"),
    cfg(
        "v4_eff_b",
        chance=19.8,
        frac=0.30,
        max_x=32,
        up_to=0.045,
        base_div=5000,
        max_stake=0.0055,
        cool_hit=150,
        cool_wo=400,
        tp=0.22,
        sl=0.18,
        boost=1.5,
        write_off=0.08,
        probe=80,
        hl_x=15,
    ),
    # Profit thrusts
    cfg("v4p_jackpot", chance=9.9, frac=0.55, max_x=80, base_div=2500, max_stake=0.015, cool_hit=25, tp=0.70, sl=0.22, boost=1.9, kelly=False, probe=35, hl_x=10),
    cfg("v4p_jackpot_tp1", chance=9.9, frac=0.55, max_x=80, base_div=2500, max_stake=0.015, cool_hit=20, tp=1.00, sl=0.25, boost=2.0, kelly=False, probe=30, hl_x=8),
    cfg("v4p_midpay", chance=14.85, frac=0.50, max_x=60, base_div=3000, max_stake=0.012, cool_hit=40, tp=0.50, boost=1.7),
    cfg("v4p_midpay_drip", chance=14.85, frac=0.50, max_x=60, base_div=3000, max_stake=0.012, cool_hit=40, tp=0.50, skip_flat=False, boost=1.7),
    cfg("v4p_sniper19", chance=19.8, frac=0.45, max_x=50, base_div=3500, max_stake=0.01, cool_hit=50, tp=0.40, boost=1.6),
    cfg("v4p_sniper19_hot", chance=19.8, frac=0.55, max_x=55, base_div=2800, max_stake=0.012, cool_hit=30, tp=0.55, boost=1.8, write_off=0.11),
    cfg("v4p_wide_window", chance=9.9, frac=0.45, max_x=70, up_to=0.07, base_div=3000, max_stake=0.012, cool_hit=35, tp=0.60, boost=1.8, hl_x=10),
    cfg("v4p_burst_no_kelly", chance=14.85, frac=0.55, max_x=65, base_div=2800, max_stake=0.014, cool_hit=25, tp=0.65, kelly=False, boost=1.85, hl_x=10),
    cfg("v4p_fast_cycle", chance=9.9, frac=0.50, max_x=75, base_div=2200, max_stake=0.016, cool_hit=15, cool_wo=150, tp=0.50, sl=0.20, boost=2.0, kelly=False, probe=25, hl_x=8),
    cfg("v4p_asymmetric", chance=9.9, frac=0.60, max_x=90, base_div=2500, max_stake=0.018, cool_hit=20, tp=0.80, sl=0.18, boost=2.0, kelly=False, write_off=0.12, hl_x=8),
    cfg("v4p_balanced_profit", chance=14.85, frac=0.42, max_x=45, base_div=4000, max_stake=0.009, cool_hit=60, tp=0.35, sl=0.20, boost=1.6, write_off=0.09),
    cfg("v4p_two_tier", chance=9.9, frac=0.48, max_x=70, up_to=0.04, base_div=3000, max_stake=0.012, cool_hit=35, tp=0.55, boost=1.7, tier2=Tier(0.075, 19.8, 0.22, 35)),
    cfg("v4p_let_run", chance=14.85, frac=0.48, max_x=55, base_div=3200, max_stake=0.011, cool_hit=45, tp=1.20, sl=0.25, boost=1.75),
    cfg("v4p_tight_sl_big_tp", chance=9.9, frac=0.52, max_x=75, base_div=2600, max_stake=0.014, cool_hit=28, tp=0.90, sl=0.15, boost=1.9, kelly=False, hl_x=9),
    cfg("v4p_drip_plus_snipe", chance=14.85, frac=0.45, max_x=50, base_div=3500, max_stake=0.01, cool_hit=70, tp=0.40, skip_flat=False, boost=1.65, probe=0),
    cfg("v4p_high_base", chance=9.9, frac=0.50, max_x=60, base_div=1800, max_stake=0.02, cool_hit=25, tp=0.55, boost=1.8, kelly=False, hl_x=10),
    cfg("v4p_mid_safe", chance=19.8, frac=0.40, max_x=40, base_div=4000, max_stake=0.008, cool_hit=80, tp=0.30, sl=0.18, boost=1.55, write_off=0.08),
    cfg("v4p_hunter", chance=9.9, frac=0.58, max_x=85, up_to=0.06, base_div=2400, max_stake=0.015, cool_hit=18, cool_wo=160, tp=0.75, sl=0.20, boost=2.0, kelly=False, probe=28, hl_x=7),
]


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "results"
    out.mkdir(parents=True, exist_ok=True)

    stage1 = []
    print(f"Candidates: {len(CANDIDATES)}")
    for i, c in enumerate(CANDIDATES):
        s = run_batch(c, n_runs=180, max_ticks=12_000, seed=21 + i)
        s["profit_score"] = profit_score(s)
        stage1.append(s)
        print(
            f"[{i+1:02d}] {s['name'][:42]:42s} med={s['median_pnl_pct']:7.2f}% "
            f"mean={s['mean_pnl_pct']:7.2f}% p90={s['p90_pnl_pct']:7.2f}% "
            f"profit={s['profit_rate']*100:5.1f}% TP={s['gain_stop_rate']*100:5.1f}% "
            f"bets={s['median_bets']:6.0f} ruin={s['ruin_rate']*100:4.1f}% "
            f"ps={s['profit_score']:7.2f}"
        )

    stage1.sort(key=lambda x: x["profit_score"], reverse=True)
    top = stage1[:8]
    print("\n=== TOP8 ===")
    for s in top:
        print(s["name"], "ps=", round(s["profit_score"], 2), "med=", round(s["median_pnl_pct"], 3))

    name_to_cfg = {c.name: c for c in CANDIDATES}
    stage2 = []
    for s in top:
        conf = run_batch(name_to_cfg[s["name"]], n_runs=700, max_ticks=12_000, seed=101)
        conf["profit_score"] = profit_score(conf)
        stage2.append(conf)
        print(
            f"CONFIRM {conf['name'][:42]:42s} med={conf['median_pnl_pct']:7.2f}% "
            f"mean={conf['mean_pnl_pct']:7.2f}% profit={conf['profit_rate']*100:5.1f}% "
            f"TP={conf['gain_stop_rate']*100:5.1f}% bets={conf['median_bets']:6.0f} "
            f"p10={conf['p10_pnl_pct']:7.2f}% ps={conf['profit_score']:7.2f}"
        )

    stage2.sort(key=lambda x: x["profit_score"], reverse=True)
    payload = {
        "objective": "raise session profit vs v4_eff_b",
        "stage1": stage1,
        "confirm": stage2,
        "winner": stage2[0]["name"],
        "winner_stats": stage2[0],
        "vs_eff_b": next(x for x in stage2 if x["name"] == "v4_eff_b")
        if any(x["name"] == "v4_eff_b" for x in stage2)
        else next(x for x in stage1 if x["name"] == "v4_eff_b"),
    }
    path = out / "hillclimb_profit.json"
    path.write_text(json.dumps(payload, indent=2))
    print("\nWINNER:", payload["winner"])
    print(json.dumps(payload["winner_stats"], indent=2))
    print("Wrote", path)


if __name__ == "__main__":
    main()
