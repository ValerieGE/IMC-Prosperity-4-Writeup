from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Iterable, Sequence


FAIR_VALUE = 920
MIN_BID = 670
MAX_BID = 920
RESERVE_STEP = 5
RESERVES = tuple(range(MIN_BID, MAX_BID + 1, RESERVE_STEP))


@dataclass(frozen=True, slots=True)
class Order:
    b1: int
    b2: int


@dataclass(frozen=True, slots=True)
class Evaluation:
    order: Order
    avg_b2: float
    first_count: int
    second_count: int
    penalty: float
    ev: float


@dataclass(frozen=True, slots=True)
class CrowdPrior:
    peak: int
    peak_mass: float
    right_tail_mass: float
    right_tail_decay: float
    right_tail_width: int
    low_extreme_mass: float
    high_extreme_mass: float
    background_mass: float
    low_extreme_max: int
    high_extreme_min: int


DEFAULT_PRIOR = CrowdPrior(
    peak=836,
    peak_mass=0.45,
    right_tail_mass=0.30,
    right_tail_decay=0.65,
    right_tail_width=30,
    low_extreme_mass=0.08,
    high_extreme_mass=0.07,
    background_mass=0.10,
    low_extreme_max=720,
    high_extreme_min=900,
)


def check_bid(value: int, label: str) -> int:
    if not MIN_BID <= value <= MAX_BID:
        raise ValueError(f"{label} must be in [{MIN_BID}, {MAX_BID}], got {value}")
    return value


def second_bid_penalty(b2: int, avg_b2: float) -> float:
    if b2 > avg_b2:
        return 1.0

    unit_margin = FAIR_VALUE - b2
    if unit_margin <= 0:
        return 0.0

    return ((FAIR_VALUE - avg_b2) / unit_margin) ** 3


def evaluate(order: Order, avg_b2: float) -> Evaluation:
    if order.b1 > order.b2:
        raise ValueError("b1 must be <= b2")
    check_bid(order.b1, "b1")
    check_bid(order.b2, "b2")

    penalty = second_bid_penalty(order.b2, avg_b2)
    total = 0.0
    first_count = 0
    second_count = 0

    for reserve in RESERVES:
        if order.b1 > reserve:
            first_count += 1
            total += FAIR_VALUE - order.b1
        elif order.b2 > reserve:
            second_count += 1
            total += (FAIR_VALUE - order.b2) * penalty

    return Evaluation(
        order=order,
        avg_b2=avg_b2,
        first_count=first_count,
        second_count=second_count,
        penalty=penalty,
        ev=total / len(RESERVES),
    )


def candidate_orders(step: int) -> Iterable[Order]:
    for b1 in range(MIN_BID, MAX_BID + 1, step):
        for b2 in range(b1, MAX_BID + 1, step):
            yield Order(b1, b2)


def solve_fixed_avg(avg_b2: float, *, step: int = 1) -> list[Evaluation]:
    results = [evaluate(order, avg_b2) for order in candidate_orders(step)]
    return sorted(results, key=lambda item: item.ev, reverse=True)


def normalize(weights: Sequence[float]) -> list[float]:
    if any(x < 0 for x in weights):
        raise ValueError("probability masses must be non-negative")
    total = sum(weights)
    if total <= 0:
        raise ValueError("probability masses sum to zero")
    return [x / total for x in weights]


def build_crowd_pmf(prior: CrowdPrior) -> list[float]:
    check_bid(prior.peak, "peak")
    check_bid(prior.low_extreme_max, "low_extreme_max")
    check_bid(prior.high_extreme_min, "high_extreme_min")

    size = MAX_BID - MIN_BID + 1
    weights = [0.0] * size

    def add(bid: int, mass: float) -> None:
        weights[bid - MIN_BID] += mass

    add(prior.peak, prior.peak_mass)

    tail: list[tuple[int, float]] = []
    for offset in range(1, prior.right_tail_width + 1):
        bid = prior.peak + offset
        if bid <= MAX_BID:
            tail.append((bid, prior.right_tail_decay ** (offset - 1)))

    tail_total = sum(w for _, w in tail)
    if tail_total > 0:
        for bid, weight in tail:
            add(bid, prior.right_tail_mass * weight / tail_total)

    low_values = list(range(MIN_BID, prior.low_extreme_max + 1))
    for bid in low_values:
        add(bid, prior.low_extreme_mass / len(low_values))

    high_values = list(range(prior.high_extreme_min, MAX_BID + 1))
    for bid in high_values:
        add(bid, prior.high_extreme_mass / len(high_values))

    for bid in range(MIN_BID, MAX_BID + 1):
        add(bid, prior.background_mass / size)

    return normalize(weights)


def mean_from_pmf(pmf: Sequence[float]) -> float:
    return sum((MIN_BID + idx) * prob for idx, prob in enumerate(pmf))


def prior_from_args(args: argparse.Namespace) -> CrowdPrior:
    base = DEFAULT_PRIOR
    return CrowdPrior(
        peak=check_bid(args.peak, "peak"),
        peak_mass=base.peak_mass if args.peak_mass is None else args.peak_mass,
        right_tail_mass=base.right_tail_mass
        if args.right_tail_mass is None
        else args.right_tail_mass,
        right_tail_decay=base.right_tail_decay
        if args.right_tail_decay is None
        else args.right_tail_decay,
        right_tail_width=base.right_tail_width
        if args.right_tail_width is None
        else args.right_tail_width,
        low_extreme_mass=base.low_extreme_mass
        if args.low_extreme_mass is None
        else args.low_extreme_mass,
        high_extreme_mass=base.high_extreme_mass
        if args.high_extreme_mass is None
        else args.high_extreme_mass,
        background_mass=base.background_mass
        if args.background_mass is None
        else args.background_mass,
        low_extreme_max=base.low_extreme_max
        if args.low_extreme_max is None
        else check_bid(args.low_extreme_max, "low_extreme_max"),
        high_extreme_min=base.high_extreme_min
        if args.high_extreme_min is None
        else check_bid(args.high_extreme_min, "high_extreme_min"),
    )


def print_top(results: Sequence[Evaluation], *, top: int) -> None:
    print("top orders")
    print(" rank   b1   b2   avg_b2  first  second  penalty        EV")
    for rank, item in enumerate(results[:top], start=1):
        print(
            f"{rank:5d}"
            f"{item.order.b1:5d}"
            f"{item.order.b2:5d}"
            f"{item.avg_b2:9.2f}"
            f"{item.first_count:7d}"
            f"{item.second_count:8d}"
            f"{item.penalty:9.5f}"
            f"{item.ev:10.5f}"
        )
    print()


def print_pmf_summary(pmf: Sequence[float], *, top: int) -> None:
    rows = sorted(
        ((MIN_BID + idx, prob) for idx, prob in enumerate(pmf)),
        key=lambda row: row[1],
        reverse=True,
    )[:top]
    print("largest crowd-prior masses")
    for bid, prob in rows:
        print(f"  b2={bid:3d}  prob={prob:.5f}")
    print()


def print_sensitivity(avg_values: Iterable[int], *, step: int) -> None:
    print("best response by assumed avg_b2")
    print(" avg_b2   b1   b2        EV")
    for avg_b2 in avg_values:
        best = solve_fixed_avg(avg_b2, step=step)[0]
        print(f"{avg_b2:7.0f}{best.order.b1:5d}{best.order.b2:5d}{best.ev:10.5f}")
    print()


def parse_avg_grid(raw: str) -> list[int]:
    values: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            pieces = [int(x) for x in part.split(":")]
            if len(pieces) == 2:
                start, end = pieces
                stride = 5
            elif len(pieces) == 3:
                start, end, stride = pieces
            else:
                raise ValueError(f"bad avg grid segment: {part}")
            values.extend(range(start, end + 1, stride))
        else:
            values.append(int(part))
    return values


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Solve Prosperity 4 Round 3 manual challenge.")
    parser.add_argument("--avg-b2", type=float, help="fixed global average second bid")
    parser.add_argument("--peak", type=int, default=DEFAULT_PRIOR.peak)
    parser.add_argument("--peak-mass", type=float)
    parser.add_argument("--right-tail-mass", type=float)
    parser.add_argument("--right-tail-decay", type=float)
    parser.add_argument("--right-tail-width", type=int)
    parser.add_argument("--low-extreme-mass", type=float)
    parser.add_argument("--high-extreme-mass", type=float)
    parser.add_argument("--background-mass", type=float)
    parser.add_argument("--low-extreme-max", type=int)
    parser.add_argument("--high-extreme-min", type=int)
    parser.add_argument("--step", type=int, default=1, help="bid grid step; use 5 if needed")
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--dist-top", type=int, default=10)
    parser.add_argument("--sensitivity", default="830:890:5")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.step <= 0:
        raise ValueError("--step must be positive")

    if args.avg_b2 is None:
        prior = prior_from_args(args)
        pmf = build_crowd_pmf(prior)
        avg_b2 = mean_from_pmf(pmf)
        print("mode: crowd prior")
        print(f"implied avg_b2: {avg_b2:.4f}")
        print_pmf_summary(pmf, top=args.dist_top)
    else:
        avg_b2 = args.avg_b2
        print("mode: fixed avg_b2")
        print(f"avg_b2: {avg_b2:.4f}")
        print()

    results = solve_fixed_avg(avg_b2, step=args.step)
    print_top(results, top=args.top)

    if args.sensitivity:
        print_sensitivity(parse_avg_grid(args.sensitivity), step=args.step)


if __name__ == "__main__":
    main()
