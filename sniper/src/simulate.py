"""
Monte Carlo for Sniper dice strategies.

Goal requested: "đánh ít mà hiệu quả" — few bets, high efficiency.
With house edge > 0, asymptotic EV is negative. Efficiency here means:
  - maximize median session P/L
  - minimize bets / total wagered
  - minimize ruin & deep drawdown
  - only fire when recovery conditions are strong; otherwise SKIP
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

HOUSE_EDGE = 1.0
MINBET = 1e-8


@dataclass(frozen=True)
class Tier:
    up_to: float
    chance: float
    frac: float
    max_x: float


@dataclass
class Config:
    name: str = "v3_baseline"
    house_edge: float = HOUSE_EDGE
    base_divisor: float = 5000.0
    write_off_pct: float = 0.12
    max_stake_pct: float = 0.005
    tiers: tuple[Tier, ...] = (
        Tier(0.04, 9.9, 0.25, 60),
        Tier(0.08, 19.8, 0.15, 40),
        Tier(9.99, 33.0, 0.08, 20),
    )
    hl_enabled: bool = True
    hl_confirm_x: float = 15.0
    hl_boost_frac: float = 1.5
    hl_default_open: bool = True
    # Selective / efficiency controls
    skip_when_gate_closed: bool = False
    skip_when_flat: bool = False  # no bet when deficit==0 (only recover)
    skip_deep_tier: bool = False  # never bet in deepest tier
    probe_every: int = 1  # if skipping, still probe 1/N rolls to update pivots
    probe_stake_mult: float = 1.0  # probe size vs base
    session_stop_gain_pct: float = 0.0
    session_stop_loss_pct: float = 0.0
    cool_after_writeoff: int = 0
    cool_after_hit: int = 0  # sit out after a recovery win
    soft_gate: bool = False
    soft_mult: float = 0.25
    bankroll_kelly_cap: bool = False
    minbet: float = MINBET
    # Simulation clock: each loop is one "tick"; skips still consume a tick
    # so we compare strategies over the same wall-time opportunity set.


def net_payout(chance: float, house_edge: float = HOUSE_EDGE) -> float:
    c = max(0.01, min(98.0, chance))
    return max(0.05, (100.0 - house_edge) / c - 1.0)


def get_tier(def_pct: float, tiers: tuple[Tier, ...]) -> tuple[int, Tier]:
    for i, t in enumerate(tiers):
        if def_pct < t.up_to:
            return i, t
    return len(tiers) - 1, tiers[-1]


@dataclass
class RunResult:
    name: str
    start: float
    end: float
    pnl_pct: float
    ticks: int
    bets: int
    skips: int
    wins: int
    losses: int
    winrate: float
    total_wagered: float
    efficiency: float  # pnl absolute / (total_wagered + eps)
    writeoffs: int
    max_dd_pct: float
    max_streak: int
    ruined: bool
    stopped_gain: bool
    stopped_loss: bool
    hl_confirms: int
    ll_confirms: int
    tier_bets: list[int]


def simulate_one(
    cfg: Config,
    start_balance: float = 1.0,
    max_ticks: int = 20_000,
    rng: np.random.Generator | None = None,
) -> RunResult:
    rng = rng or np.random.default_rng()
    balance = float(start_balance)
    start = balance
    hwm = balance
    base = max(cfg.minbet, round(balance / cfg.base_divisor, 8))

    ticks = 0
    bets = 0
    skips = 0
    wins = 0
    losses = 0
    cur_streak = 0
    max_streak = 0
    writeoffs = 0
    max_deficit_pct = 0.0
    tier_bets = [0, 0, 0]
    total_wagered = 0.0
    cool_left = 0
    tick_counter = 0

    pivot_low = balance
    prev_pivot: float | None = None
    gate_open = cfg.hl_default_open
    hl_confirms = 0
    ll_confirms = 0
    stopped_gain = False
    stopped_loss = False

    chance = cfg.tiers[0].chance

    def recalc_base() -> None:
        nonlocal base
        base = max(cfg.minbet, round(balance / cfg.base_divisor, 8))

    def reset_pivots() -> None:
        nonlocal pivot_low, prev_pivot, gate_open
        pivot_low = balance
        prev_pivot = None
        gate_open = cfg.hl_default_open

    def update_pivot() -> None:
        nonlocal pivot_low, prev_pivot, gate_open, hl_confirms, ll_confirms
        if not cfg.hl_enabled:
            return
        if balance < pivot_low:
            pivot_low = balance
        elif balance - pivot_low >= base * cfg.hl_confirm_x:
            if prev_pivot is not None:
                if pivot_low > prev_pivot:
                    gate_open = True
                    hl_confirms += 1
                else:
                    gate_open = False
                    ll_confirms += 1
            prev_pivot = pivot_low
            pivot_low = balance

    def calc_stake(deficit: float, t: Tier, probing: bool = False) -> float:
        if probing:
            return max(cfg.minbet, round(base * cfg.probe_stake_mult, 8))

        frac = t.frac
        if cfg.hl_enabled:
            if gate_open:
                frac *= cfg.hl_boost_frac
            elif cfg.soft_gate:
                frac *= cfg.soft_mult
            else:
                frac = 0.0
        if cool_left > 0:
            frac = 0.0

        s = base
        if deficit > 0 and frac > 0:
            s = base + deficit * frac / net_payout(t.chance, cfg.house_edge)

        s = min(s, base * t.max_x, balance * cfg.max_stake_pct, balance)
        if cfg.bankroll_kelly_cap:
            s *= max(0.15, min(1.0, balance / start))
        return max(cfg.minbet, round(min(s, balance), 8))

    while ticks < max_ticks:
        if balance < cfg.minbet * 2:
            break
        if cfg.session_stop_gain_pct > 0 and balance >= start * (1 + cfg.session_stop_gain_pct):
            stopped_gain = True
            break
        if cfg.session_stop_loss_pct > 0 and balance <= start * (1 - cfg.session_stop_loss_pct):
            stopped_loss = True
            break

        deficit = hwm - balance
        def_pct = deficit / hwm if hwm > 0 else 0.0
        ti, t = get_tier(def_pct, cfg.tiers)
        chance = t.chance

        # Decide whether to bet this tick
        want_bet = True
        probing = False
        if cool_left > 0:
            want_bet = False
        if cfg.skip_when_flat and deficit <= 0:
            want_bet = False
        if cfg.skip_when_gate_closed and cfg.hl_enabled and not gate_open:
            want_bet = False
        if cfg.skip_deep_tier and ti >= len(cfg.tiers) - 1 and deficit > 0:
            # deepest tier: skip recovery chase entirely
            want_bet = False
        # When flat and not skip_when_flat, still bet base (grind mode)

        if not want_bet:
            tick_counter += 1
            # probe_every <= 0 disables probes entirely
            if cfg.probe_every > 0 and tick_counter % cfg.probe_every == 0:
                want_bet = True
                probing = True
            else:
                skips += 1
                ticks += 1
                if cool_left > 0:
                    cool_left -= 1
                # still track unrealized pivot low while idle
                if balance < pivot_low:
                    pivot_low = balance
                continue

        stake = calc_stake(deficit, t, probing=probing)
        # Place bet
        win = rng.random() * 100.0 < chance
        payout = net_payout(chance, cfg.house_edge)
        total_wagered += stake
        if win:
            balance += stake * payout
            wins += 1
            cur_streak = 0
            if not probing and cfg.cool_after_hit > 0:
                # space out action after any real hit (efficiency mode)
                cool_left = max(cool_left, cfg.cool_after_hit)
        else:
            balance -= stake
            losses += 1
            cur_streak += 1
            max_streak = max(max_streak, cur_streak)

        bets += 1
        ticks += 1
        if cool_left > 0:
            cool_left -= 1

        if ti < 3 and not probing:
            tier_bets[ti] += 1

        if balance < cfg.minbet * 2:
            break

        if balance > hwm:
            hwm = balance
            recalc_base()

        update_pivot()

        deficit = hwm - balance
        def_pct = deficit / hwm if hwm > 0 else 0.0
        max_deficit_pct = max(max_deficit_pct, def_pct)

        if deficit >= hwm * cfg.write_off_pct:
            writeoffs += 1
            hwm = balance
            recalc_base()
            reset_pivots()
            if cfg.cool_after_writeoff > 0:
                cool_left = max(cool_left, cfg.cool_after_writeoff)

    ruined = balance < start * 0.5 or balance < cfg.minbet * 2
    pnl_abs = balance - start
    wr = (wins / bets * 100.0) if bets else 0.0
    eff = pnl_abs / (total_wagered + 1e-12)
    return RunResult(
        name=cfg.name,
        start=start,
        end=balance,
        pnl_pct=pnl_abs / start * 100.0,
        ticks=ticks,
        bets=bets,
        skips=skips,
        wins=wins,
        losses=losses,
        winrate=wr,
        total_wagered=total_wagered,
        efficiency=eff,
        writeoffs=writeoffs,
        max_dd_pct=max_deficit_pct * 100.0,
        max_streak=max_streak,
        ruined=ruined,
        stopped_gain=stopped_gain,
        stopped_loss=stopped_loss,
        hl_confirms=hl_confirms,
        ll_confirms=ll_confirms,
        tier_bets=tier_bets,
    )


def summarize(results: list[RunResult]) -> dict[str, Any]:
    ends = np.array([r.end for r in results], dtype=float)
    pnls = np.array([r.pnl_pct for r in results], dtype=float)
    dds = np.array([r.max_dd_pct for r in results], dtype=float)
    wrs = np.array([r.winrate for r in results], dtype=float)
    bets = np.array([r.bets for r in results], dtype=float)
    skips = np.array([r.skips for r in results], dtype=float)
    wos = np.array([r.writeoffs for r in results], dtype=float)
    wagered = np.array([r.total_wagered for r in results], dtype=float)
    eff = np.array([r.efficiency for r in results], dtype=float)
    ruined = np.array([1.0 if r.ruined else 0.0 for r in results])
    profit = np.array([1.0 if r.end > r.start else 0.0 for r in results])
    gain_stop = np.array([1.0 if r.stopped_gain else 0.0 for r in results])
    log_g = np.log(np.maximum(ends, 1e-12) / results[0].start)

    # Efficiency score: few bets + good median growth + low ruin
    # Penalize high wager volume hard (house edge burns volume)
    score = float(
        np.median(log_g) * 120
        + np.median(eff) * 800
        + np.mean(profit) * 15
        + np.mean(gain_stop) * 8
        - np.mean(ruined) * 50
        - np.percentile(dds, 90) * 0.2
        - np.log1p(np.median(bets)) * 3
        - np.log1p(np.median(wagered) / results[0].start) * 5
    )

    return {
        "n": len(results),
        "name": results[0].name,
        "median_pnl_pct": float(np.median(pnls)),
        "mean_pnl_pct": float(np.mean(pnls)),
        "p10_pnl_pct": float(np.percentile(pnls, 10)),
        "p90_pnl_pct": float(np.percentile(pnls, 90)),
        "median_bets": float(np.median(bets)),
        "median_skips": float(np.median(skips)),
        "median_wagered": float(np.median(wagered)),
        "median_efficiency": float(np.median(eff)),
        "mean_winrate": float(np.mean(wrs)),
        "median_dd_pct": float(np.median(dds)),
        "p90_dd_pct": float(np.percentile(dds, 90)),
        "mean_writeoffs": float(np.mean(wos)),
        "ruin_rate": float(np.mean(ruined)),
        "profit_rate": float(np.mean(profit)),
        "gain_stop_rate": float(np.mean(gain_stop)),
        "median_log_growth": float(np.median(log_g)),
        "score": score,
    }


def run_batch(
    cfg: Config,
    n_runs: int = 300,
    start_balance: float = 1.0,
    max_ticks: int = 20_000,
    seed: int = 42,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    results = [
        simulate_one(cfg, start_balance=start_balance, max_ticks=max_ticks, rng=rng)
        for _ in range(n_runs)
    ]
    return summarize(results)


# ---- Variants: baseline grind vs selective "ít đánh" ----

T3_V3 = (
    Tier(0.04, 9.9, 0.25, 60),
    Tier(0.08, 19.8, 0.15, 40),
    Tier(9.99, 33.0, 0.08, 20),
)

T3_SELECT = (
    Tier(0.03, 19.8, 0.20, 30),  # only snipe mid-chance when shallow
    Tier(0.055, 33.0, 0.10, 15),
    Tier(9.99, 49.5, 0.0, 1),  # deep: no recovery frac
)

T2_SNIPER = (
    Tier(0.04, 24.75, 0.22, 25),
    Tier(9.99, 49.5, 0.0, 1),
)

VARIANTS: dict[str, Config] = {
    "v3_baseline_24_7": Config(
        name="v3_baseline_24_7",
        tiers=T3_V3,
    ),
    "v3_skip_gate_closed": Config(
        name="v3_skip_gate_closed",
        tiers=T3_V3,
        skip_when_gate_closed=True,
        probe_every=25,
        probe_stake_mult=1.0,
        session_stop_gain_pct=0.30,
        session_stop_loss_pct=0.25,
    ),
    "v4_snipe_only": Config(
        name="v4_snipe_only",
        base_divisor=4000,
        write_off_pct=0.08,
        max_stake_pct=0.006,
        tiers=T2_SNIPER,
        hl_boost_frac=1.4,
        skip_when_gate_closed=True,
        skip_when_flat=True,
        skip_deep_tier=True,
        probe_every=40,
        probe_stake_mult=0.5,
        cool_after_hit=80,
        cool_after_writeoff=300,
        session_stop_gain_pct=0.20,
        session_stop_loss_pct=0.18,
        bankroll_kelly_cap=True,
    ),
    "v4_snipe_strict": Config(
        name="v4_snipe_strict",
        base_divisor=3500,
        write_off_pct=0.07,
        max_stake_pct=0.007,
        tiers=(
            Tier(0.035, 19.8, 0.28, 35),
            Tier(9.99, 49.5, 0.0, 1),
        ),
        hl_confirm_x=12,
        hl_boost_frac=1.5,
        hl_default_open=False,
        skip_when_gate_closed=True,
        skip_when_flat=True,
        skip_deep_tier=True,
        probe_every=50,
        probe_stake_mult=0.5,
        cool_after_hit=120,
        cool_after_writeoff=400,
        session_stop_gain_pct=0.15,
        session_stop_loss_pct=0.15,
        bankroll_kelly_cap=True,
    ),
    "v4_selective_tiers": Config(
        name="v4_selective_tiers",
        base_divisor=5000,
        write_off_pct=0.09,
        max_stake_pct=0.005,
        tiers=T3_SELECT,
        hl_boost_frac=1.35,
        skip_when_gate_closed=True,
        skip_when_flat=False,
        skip_deep_tier=True,
        probe_every=30,
        cool_after_hit=60,
        cool_after_writeoff=250,
        session_stop_gain_pct=0.25,
        session_stop_loss_pct=0.20,
        bankroll_kelly_cap=True,
    ),
    # Tuned champion candidates (ít đánh)
    "v4_eff_a": Config(
        name="v4_eff_a",
        base_divisor=4500,
        write_off_pct=0.075,
        max_stake_pct=0.0065,
        tiers=(
            Tier(0.04, 24.75, 0.25, 28),
            Tier(9.99, 49.5, 0.0, 1),
        ),
        hl_confirm_x=12,
        hl_boost_frac=1.45,
        hl_default_open=True,
        skip_when_gate_closed=True,
        skip_when_flat=True,
        skip_deep_tier=True,
        probe_every=60,
        probe_stake_mult=0.4,
        cool_after_hit=100,
        cool_after_writeoff=350,
        session_stop_gain_pct=0.18,
        session_stop_loss_pct=0.16,
        bankroll_kelly_cap=True,
    ),
    "v4_eff_b": Config(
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
    ),
    "v4_eff_c": Config(
        # Even rarer: only snipe after HL confirm, higher chance, smaller chase
        name="v4_eff_c",
        base_divisor=4000,
        write_off_pct=0.07,
        max_stake_pct=0.007,
        tiers=(
            Tier(0.035, 33.0, 0.22, 20),
            Tier(9.99, 49.5, 0.0, 1),
        ),
        hl_confirm_x=10,
        hl_boost_frac=1.35,
        hl_default_open=False,
        skip_when_gate_closed=True,
        skip_when_flat=True,
        skip_deep_tier=True,
        probe_every=70,
        probe_stake_mult=0.3,
        cool_after_hit=180,
        cool_after_writeoff=450,
        session_stop_gain_pct=0.15,
        session_stop_loss_pct=0.14,
        bankroll_kelly_cap=True,
    ),
}


def main() -> None:
    out_dir = Path(__file__).resolve().parents[1] / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    theory = []
    for chance in [9.9, 19.8, 24.75, 33.0, 49.5, 66.0]:
        p = chance / 100.0
        pay = net_payout(chance)
        ev = p * pay - (1 - p)
        theory.append({"chance": chance, "payout_net": pay, "ev_per_unit": ev})

    summaries = []
    for name, cfg in VARIANTS.items():
        s = run_batch(cfg, n_runs=250, max_ticks=12_000, seed=7)
        summaries.append(s)
        print(
            f"{name:22s} score={s['score']:7.2f} "
            f"medPnL={s['median_pnl_pct']:6.2f}% "
            f"bets={s['median_bets']:7.0f} "
            f"eff={s['median_efficiency']*100:6.3f}% "
            f"ruin={s['ruin_rate']*100:4.1f}% "
            f"profit={s['profit_rate']*100:4.1f}% "
            f"WR={s['mean_winrate']:4.1f}% "
            f"TP={s['gain_stop_rate']*100:4.1f}%"
        )

    summaries.sort(key=lambda x: x["score"], reverse=True)
    payload = {
        "objective": "it danh ma hieu qua — minimize bets/wagered, maximize median session PnL & survival",
        "house_edge_theory": theory,
        "hard_truth": (
            "Moi don cuoc co EV ~ -1% stake. Khong the tang edge bang cach doi chance/stake. "
            "Cach dung: giam tong volume cuoc, chi banh khi setup phuc hoi manh, "
            "chot lai session, bo deep chase."
        ),
        "ranking": summaries,
        "winner": summaries[0]["name"],
    }
    path = out_dir / "efficiency_comparison.json"
    path.write_text(json.dumps(payload, indent=2))
    print("\nWinner:", payload["winner"])
    print("Wrote", path)


if __name__ == "__main__":
    main()
