"""Quick confirmation: v4_eff_b vs baseline at higher sample."""

from __future__ import annotations

import json
from pathlib import Path

from simulate import Config, Tier, run_batch

BASE = Config(name="v3_baseline_24_7")
EFF_B = Config(
    name="v4_eff_b",
    base_divisor=5000,
    write_off_pct=0.08,
    max_stake_pct=0.0055,
    tiers=(
        Tier(0.045, 19.8, 0.30, 32),
        Tier(9.99, 49.5, 0.0, 1),
    ),
    hl_confirm_x=15,
    hl_boost_frac=1.5,
    skip_when_gate_closed=True,
    skip_when_flat=True,
    skip_deep_tier=True,
    probe_every=80,
    probe_stake_mult=0.35,
    cool_after_hit=150,
    cool_after_writeoff=400,
    session_stop_gain_pct=0.22,
    session_stop_loss_pct=0.18,
    bankroll_kelly_cap=True,
)

# DiceBot cannot truly idle: model idle as minbet
EFF_B_MINBET_IDLE = Config(
    name="v4_eff_b_minbet_idle",
    base_divisor=5000,
    write_off_pct=0.08,
    max_stake_pct=0.0055,
    tiers=(
        Tier(0.045, 19.8, 0.30, 32),
        Tier(9.99, 49.5, 0.0, 1),
    ),
    hl_confirm_x=15,
    hl_boost_frac=1.5,
    skip_when_gate_closed=False,  # handled via stake=minbet below using soft path
    skip_when_flat=False,
    skip_deep_tier=False,
    probe_every=0,
    cool_after_hit=150,
    cool_after_writeoff=400,
    session_stop_gain_pct=0.22,
    session_stop_loss_pct=0.18,
    bankroll_kelly_cap=True,
    # reuse soft_gate + skip flags differently: we patch via dedicated sim flags
    soft_gate=True,
    soft_mult=0.0,
)


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "results"
    rows = []
    for cfg, ticks in [(BASE, 12_000), (EFF_B, 12_000)]:
        s = run_batch(cfg, n_runs=800, max_ticks=ticks, seed=99)
        rows.append(s)
        print(
            f"{s['name']:20s} medPnL={s['median_pnl_pct']:6.2f}% "
            f"bets={s['median_bets']:7.0f} eff={s['median_efficiency']*100:7.3f}% "
            f"profit={s['profit_rate']*100:5.1f}% ruin={s['ruin_rate']*100:4.1f}% "
            f"score={s['score']:.2f}"
        )
    rows.sort(key=lambda x: x["score"], reverse=True)
    (out / "hillclimb_eff.json").write_text(
        json.dumps({"n_runs": 800, "ranking": rows, "winner": rows[0]["name"]}, indent=2)
    )
    print("winner:", rows[0]["name"])


if __name__ == "__main__":
    main()
