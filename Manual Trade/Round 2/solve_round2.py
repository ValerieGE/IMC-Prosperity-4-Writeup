from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from typing import Iterable, Sequence


BUDGET = 50_000
MAX_PCT = 100


@dataclass(frozen=True, slots=True)
class Allocation:
    research: int
    scale: int
    speed: int

    @property
    def used(self) -> int:
        return self.research + self.scale + self.speed

    @property
    def cost(self) -> float:
        return BUDGET * self.used / MAX_PCT


@dataclass(frozen=True, slots=True)
class Evaluation:
    allocation: Allocation
    research_value: float
    scale_value: float
    speed_multiplier: float
    gross_pnl: float
    net_pnl: float


@dataclass(frozen=True, slots=True)
class SpeedPrior:
    name: str
    peaks: tuple[int, ...]
    zero_mass: float
    peak_mass: float
    right_tail_mass: float
    background_mass: float
    right_tail_decay: float
    right_tail_width: int


PRIORS: dict[str, SpeedPrior] = {
    "base": SpeedPrior(
        name="base",
        peaks=(30,),
        zero_mass=0.08,
        peak_mass=0.35,
        right_tail_mass=0.45,
        background_mass=0.12,
        right_tail_decay=0.62,
        right_tail_width=25,
    ),
    "concentrated": SpeedPrior(
        name="concentrated",
        peaks=(30,),
        zero_mass=0.12,
        peak_mass=0.48,
        right_tail_mass=0.30,
        background_mass=0.10,
        right_tail_decay=0.50,
        right_tail_width=20,
    ),
    "right_tail": SpeedPrior(
        name="right_tail",
        peaks=(30,),
        zero_mass=0.05,
        peak_mass=0.25,
        right_tail_mass=0.60,
        background_mass=0.10,
        right_tail_decay=0.75,
        right_tail_width=35,
    ),
}


def research_value(percent: int) -> float:
    return 200_000 * math.log1p(percent) / math.log1p(100)


def scale_value(percent: int) -> float:
    return 7.0 * percent / 100


def check_percent(value: int, label: str) -> int:
    if not 0 <= value <= MAX_PCT:
        raise ValueError(f"{label} must be in [0, 100], got {value}")
    return value


def parse_peaks(raw: str | None, default: tuple[int, ...]) -> tuple[int, ...]:
    if raw is None:
        return default
    peaks = tuple(check_percent(int(x), "peak") for x in raw.split(",") if x.strip())
    if not peaks:
        raise ValueError("at least one peak is required")
    return tuple(sorted(set(peaks)))


def normalize(weights: Sequence[float]) -> list[float]:
    if any(x < 0 for x in weights):
        raise ValueError("distribution masses must be non-negative")
    total = sum(weights)
    if total <= 0:
        raise ValueError("distribution has zero total mass")
    return [x / total for x in weights]


def build_speed_pmf(prior: SpeedPrior) -> list[float]:
    pmf = [0.0] * (MAX_PCT + 1)
    pmf[0] += prior.zero_mass

    for peak in prior.peaks:
        check_percent(peak, "peak")
        pmf[peak] += prior.peak_mass / len(prior.peaks)

    tail_weights: list[tuple[int, float]] = []
    for peak in prior.peaks:
        for offset in range(1, prior.right_tail_width + 1):
            speed = peak + offset
            if speed <= MAX_PCT:
                tail_weights.append((speed, prior.right_tail_decay ** (offset - 1)))

    tail_total = sum(weight for _, weight in tail_weights)
    if tail_total > 0:
        for speed, weight in tail_weights:
            pmf[speed] += prior.right_tail_mass * weight / tail_total

    for speed in range(MAX_PCT + 1):
        pmf[speed] += prior.background_mass / (MAX_PCT + 1)

    return normalize(pmf)


def speed_multipliers(pmf: Sequence[float], *, rank_mode: str) -> list[float]:
    """
    Convert an opponent speed PMF into a multiplier curve.

    rank_mode='lowest':
        Approximate the contest as a large population and linearly map
        the highest observed rank to 0.9 and the lowest observed rank to 0.1.

    rank_mode='count':
        Sensitivity mode using the simpler 0.9 - 0.8 * P(opponent speed > v).
    """
    if rank_mode not in {"lowest", "count"}:
        raise ValueError("rank_mode must be 'lowest' or 'count'")

    above = [0.0] * (MAX_PCT + 1)
    running = 0.0
    for speed in range(MAX_PCT, -1, -1):
        above[speed] = running
        running += pmf[speed]

    if rank_mode == "count":
        return [0.9 - 0.8 * above[speed] for speed in range(MAX_PCT + 1)]

    min_speed = next(i for i, p in enumerate(pmf) if p > 0)
    denom = above[min_speed]
    curve: list[float] = []

    for speed in range(MAX_PCT + 1):
        if denom <= 1e-15:
            value = 0.9 if speed >= min_speed else 0.1
        elif speed <= min_speed:
            value = 0.1
        else:
            value = 0.9 - 0.8 * above[speed] / denom
        curve.append(max(0.1, min(0.9, value)))

    return curve


def evaluate(allocation: Allocation, speed_curve: Sequence[float]) -> Evaluation:
    r = research_value(allocation.research)
    s = scale_value(allocation.scale)
    m = speed_curve[allocation.speed]
    gross = r * s * m
    return Evaluation(allocation, r, s, m, gross, gross - allocation.cost)


def feasible_allocations(step: int) -> Iterable[Allocation]:
    for research in range(0, MAX_PCT + 1, step):
        for scale in range(0, MAX_PCT - research + 1, step):
            for speed in range(0, MAX_PCT - research - scale + 1, step):
                yield Allocation(research, scale, speed)


def solve(speed_curve: Sequence[float], *, step: int) -> list[Evaluation]:
    results = [evaluate(a, speed_curve) for a in feasible_allocations(step)]
    return sorted(results, key=lambda x: x.net_pnl, reverse=True)


def make_prior(args: argparse.Namespace, name: str) -> SpeedPrior:
    base = PRIORS[name]
    return SpeedPrior(
        name=name,
        peaks=parse_peaks(args.peaks, base.peaks),
        zero_mass=base.zero_mass if args.zero_mass is None else args.zero_mass,
        peak_mass=base.peak_mass if args.peak_mass is None else args.peak_mass,
        right_tail_mass=base.right_tail_mass
        if args.right_tail_mass is None
        else args.right_tail_mass,
        background_mass=base.background_mass if args.background_mass is None else args.background_mass,
        right_tail_decay=base.right_tail_decay
        if args.right_tail_decay is None
        else args.right_tail_decay,
        right_tail_width=base.right_tail_width
        if args.right_tail_width is None
        else args.right_tail_width,
    )


def print_pmf(pmf: Sequence[float], *, top: int) -> None:
    rows = sorted(enumerate(pmf), key=lambda row: row[1], reverse=True)[:top]
    print("largest speed prior masses")
    for speed, prob in rows:
        print(f"  speed={speed:3d}  prob={prob:.5f}")
    print()


def print_results(results: Sequence[Evaluation], *, top: int) -> None:
    print("top allocations")
    print(" rank   r   s   v  used  speed_mult     gross_pnl      net_pnl")
    for rank, item in enumerate(results[:top], start=1):
        a = item.allocation
        print(
            f"{rank:5d}"
            f"{a.research:4d}"
            f"{a.scale:4d}"
            f"{a.speed:4d}"
            f"{a.used:6d}"
            f"{item.speed_multiplier:12.6f}"
            f"{item.gross_pnl:14.2f}"
            f"{item.net_pnl:13.2f}"
        )
    print()


def run_one(args: argparse.Namespace) -> None:
    prior = make_prior(args, args.scenario)
    pmf = build_speed_pmf(prior)
    curve = speed_multipliers(pmf, rank_mode=args.rank_mode)
    results = solve(curve, step=args.step)

    print(f"scenario  : {prior.name}")
    print(f"peaks     : {','.join(map(str, prior.peaks))}")
    print(f"rank mode : {args.rank_mode}")
    print()
    print_pmf(pmf, top=args.dist_top)
    print_results(results, top=args.top)


def run_all(args: argparse.Namespace) -> None:
    print("best allocation by scenario")
    print(" scenario       r   s   v  used  speed_mult      net_pnl")
    for name in PRIORS:
        prior = make_prior(args, name)
        pmf = build_speed_pmf(prior)
        curve = speed_multipliers(pmf, rank_mode=args.rank_mode)
        best = solve(curve, step=args.step)[0]
        a = best.allocation
        print(
            f" {name:<12}"
            f"{a.research:4d}"
            f"{a.scale:4d}"
            f"{a.speed:4d}"
            f"{a.used:6d}"
            f"{best.speed_multiplier:12.6f}"
            f"{best.net_pnl:13.2f}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Solve Prosperity 4 Round 2 manual challenge.")
    parser.add_argument("--scenario", choices=sorted(PRIORS), default="base")
    parser.add_argument("--all-scenarios", action="store_true")
    parser.add_argument("--rank-mode", choices=("lowest", "count"), default="lowest")
    parser.add_argument("--peaks", help="comma-separated speed peak values, e.g. 30 or 30,35")
    parser.add_argument("--zero-mass", type=float)
    parser.add_argument("--peak-mass", type=float)
    parser.add_argument("--right-tail-mass", type=float)
    parser.add_argument("--background-mass", type=float)
    parser.add_argument("--right-tail-decay", type=float)
    parser.add_argument("--right-tail-width", type=int)
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--dist-top", type=int, default=12)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.step <= 0:
        raise ValueError("--step must be positive")
    if args.all_scenarios:
        run_all(args)
    else:
        run_one(args)


if __name__ == "__main__":
    main()
