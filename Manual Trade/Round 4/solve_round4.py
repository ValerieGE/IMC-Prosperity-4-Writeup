from __future__ import annotations

import argparse
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize


TRADING_DAYS_PER_YEAR = 252
STEPS_PER_DAY = 4
STEPS_PER_YEAR = TRADING_DAYS_PER_YEAR * STEPS_PER_DAY

S0 = 50.0
SIGMA = 2.51
CONTRACT_SIZE = 3_000.0
SCORE_PATHS = 100


@dataclass(frozen=True, slots=True)
class Contract:
    name: str
    bid: float
    ask: float
    max_volume: int


CONTRACTS = [
    Contract("AC", 49.975, 50.025, 200),
    Contract("AC_50_P", 12.00, 12.05, 50),
    Contract("AC_50_C", 12.00, 12.05, 50),
    Contract("AC_35_P", 4.33, 4.35, 50),
    Contract("AC_40_P", 6.50, 6.55, 50),
    Contract("AC_45_P", 9.05, 9.10, 50),
    Contract("AC_60_C", 8.80, 8.85, 50),
    Contract("AC_50_P_2", 9.70, 9.75, 50),
    Contract("AC_50_C_2", 9.70, 9.75, 50),
    Contract("AC_50_CO", 22.20, 22.30, 50),
    Contract("AC_40_BP", 5.00, 5.10, 50),
    Contract("AC_45_KO", 0.150, 0.175, 500),
]

NAMES = [c.name for c in CONTRACTS]
BID = np.array([c.bid for c in CONTRACTS], dtype=float)
ASK = np.array([c.ask for c in CONTRACTS], dtype=float)
MAX_VOLUME = np.array([c.max_volume for c in CONTRACTS], dtype=int)


def weeks_to_years(weeks: float) -> float:
    return weeks * 5.0 / TRADING_DAYS_PER_YEAR


def steps_for_weeks(weeks: float) -> int:
    return int(round(weeks * 5.0 * STEPS_PER_DAY))


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_call(strike: float, years: float) -> float:
    vol_sqrt_t = SIGMA * math.sqrt(years)
    d1 = (math.log(S0 / strike) + 0.5 * SIGMA * SIGMA * years) / vol_sqrt_t
    d2 = d1 - vol_sqrt_t
    return S0 * norm_cdf(d1) - strike * norm_cdf(d2)


def bs_put(strike: float, years: float) -> float:
    return bs_call(strike, years) - S0 + strike


def binary_put(strike: float, payout: float, years: float) -> float:
    vol_sqrt_t = SIGMA * math.sqrt(years)
    d2 = (math.log(S0 / strike) - 0.5 * SIGMA * SIGMA * years) / vol_sqrt_t
    return payout * norm_cdf(-d2)


def analytic_fair_values() -> np.ndarray:
    t2 = weeks_to_years(2)
    t3 = weeks_to_years(3)
    fair = np.empty(len(CONTRACTS), dtype=float)
    fair[0] = S0
    fair[1] = bs_put(50, t3)
    fair[2] = bs_call(50, t3)
    fair[3] = bs_put(35, t3)
    fair[4] = bs_put(40, t3)
    fair[5] = bs_put(45, t3)
    fair[6] = bs_call(60, t3)
    fair[7] = bs_put(50, t2)
    fair[8] = bs_call(50, t2)
    fair[9] = bs_call(50, t3) + bs_put(50, t2)
    fair[10] = binary_put(40, 10.0, t3)
    fair[11] = np.nan
    return fair


def payoff_matrix_from_normals(z: np.ndarray) -> np.ndarray:
    dt = 1.0 / STEPS_PER_YEAR
    log_inc = (-0.5 * SIGMA * SIGMA * dt) + SIGMA * math.sqrt(dt) * z
    paths = S0 * np.exp(np.cumsum(log_inc, axis=1))

    s2 = paths[:, steps_for_weeks(2) - 1]
    s3 = paths[:, steps_for_weeks(3) - 1]
    min_s = paths.min(axis=1)

    pay = np.empty((z.shape[0], len(CONTRACTS)), dtype=float)
    pay[:, 0] = s3
    pay[:, 1] = np.maximum(50.0 - s3, 0.0)
    pay[:, 2] = np.maximum(s3 - 50.0, 0.0)
    pay[:, 3] = np.maximum(35.0 - s3, 0.0)
    pay[:, 4] = np.maximum(40.0 - s3, 0.0)
    pay[:, 5] = np.maximum(45.0 - s3, 0.0)
    pay[:, 6] = np.maximum(s3 - 60.0, 0.0)
    pay[:, 7] = np.maximum(50.0 - s2, 0.0)
    pay[:, 8] = np.maximum(s2 - 50.0, 0.0)
    pay[:, 9] = np.where(s2 >= 50.0, np.maximum(s3 - 50.0, 0.0), np.maximum(50.0 - s3, 0.0))
    pay[:, 10] = np.where(s3 < 40.0, 10.0, 0.0)
    pay[:, 11] = np.where(min_s >= 35.0, np.maximum(45.0 - s3, 0.0), 0.0)
    return pay


def simulate_moments(paths: int, chunk: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    total = 0
    n = len(CONTRACTS)
    sum_pay = np.zeros(n)
    sum_cross = np.zeros((n, n))

    while total < paths:
        pair_count = min(max(chunk // 2, 1), (paths - total + 1) // 2)
        z = rng.standard_normal((pair_count, steps_for_weeks(3)))
        z = np.vstack([z, -z])
        if total + z.shape[0] > paths:
            z = z[: paths - total]
        pay = payoff_matrix_from_normals(z)
        total += pay.shape[0]
        sum_pay += pay.sum(axis=0)
        sum_cross += pay.T @ pay

    sample_mean = sum_pay / total
    cov = sum_cross / total - np.outer(sample_mean, sample_mean)

    fair = analytic_fair_values()
    fair[11] = sample_mean[11]
    return fair, cov


def empirical_score_stats(q: np.ndarray, paths: int, chunk: int, seed: int) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    prices = np.where(q >= 0, ASK, BID)
    total = 0
    values = []
    while total < paths:
        m = min(chunk, paths - total)
        z = rng.standard_normal((m, steps_for_weeks(3)))
        pay = payoff_matrix_from_normals(z)
        pnl = CONTRACT_SIZE * ((pay - prices) @ q)
        values.append(pnl)
        total += m
    pnl = np.concatenate(values)
    score = pnl[: (pnl.size // SCORE_PATHS) * SCORE_PATHS].reshape(-1, SCORE_PATHS).mean(axis=1)
    return {
        "median": float(np.quantile(score, 0.50)),
        "p05": float(np.quantile(score, 0.05)),
        "p01": float(np.quantile(score, 0.01)),
        "loss_prob": float(np.mean(score < 0.0)),
    }


def build_math(fair: np.ndarray, cov: np.ndarray):
    buy_edge = (fair - ASK) * CONTRACT_SIZE
    sell_edge = (BID - fair) * CONTRACT_SIZE

    def mean(q: np.ndarray) -> float:
        q = np.asarray(q, dtype=float)
        return float(np.sum(np.where(q >= 0, q * buy_edge, (-q) * sell_edge)))

    def score_sd(q: np.ndarray) -> float:
        q = np.asarray(q, dtype=float)
        var = float(q @ cov @ q)
        return float(CONTRACT_SIZE * math.sqrt(max(var, 0.0)) / math.sqrt(SCORE_PATHS))

    return buy_edge, sell_edge, mean, score_sd


def solve_frontier(fair: np.ndarray, cov: np.ndarray, limits: list[float]) -> list[tuple[float, np.ndarray, float, float]]:
    buy_edge, sell_edge, mean, score_sd = build_math(fair, cov)
    n = len(CONTRACTS)
    vol = MAX_VOLUME.astype(int)

    def solve_continuous(limit: float) -> np.ndarray:
        bounds = [(0.0, float(v)) for v in vol] + [(0.0, float(v)) for v in vol]

        def unpack(x: np.ndarray) -> np.ndarray:
            return x[:n] - x[n:]

        def objective(x: np.ndarray) -> float:
            return -float(x[:n] @ buy_edge + x[n:] @ sell_edge)

        def risk_constraint(x: np.ndarray) -> float:
            return limit * limit - score_sd(unpack(x)) ** 2

        mean_only = np.zeros(n)
        for i in range(n):
            if buy_edge[i] > max(0.0, sell_edge[i]):
                mean_only[i] = vol[i]
            elif sell_edge[i] > 0.0:
                mean_only[i] = -vol[i]

        starts = [np.zeros(2 * n)]
        for scale in (0.25, 0.50, 0.75, 1.00):
            q = mean_only * scale
            starts.append(np.r_[np.maximum(q, 0.0), np.maximum(-q, 0.0)])
        for q in (
            [0, 0, 22, 0, 0, 50, 0, 50, 50, -50, -50, 500],
            [0, 0, 40, 0, 0, 46, 0, 50, 20, -50, -50, 500],
            [0, 0, 43, -6, 0, 50, 0, 50, 15, -50, -50, 341],
        ):
            q = np.asarray(q, dtype=float)
            sd = score_sd(q)
            if sd > limit and sd > 0.0:
                q *= 0.98 * limit / sd
            starts.append(np.r_[np.maximum(q, 0.0), np.maximum(-q, 0.0)])

        best = None
        for start in starts:
            res = minimize(
                objective,
                start,
                method="SLSQP",
                bounds=bounds,
                constraints=[{"type": "ineq", "fun": risk_constraint}],
                options={"maxiter": 1500, "ftol": 1e-7, "disp": False},
            )
            if best is None or res.fun < best.fun:
                best = res
        assert best is not None
        return best.x[:n] - best.x[n:]

    def repair(q: np.ndarray, limit: float) -> np.ndarray:
        q = np.clip(np.rint(q), -vol, vol).astype(int)
        while score_sd(q) > limit + 1e-9:
            current_mean = mean(q)
            current_sd = score_sd(q)
            best = None
            for i in range(n):
                if q[i] == 0:
                    continue
                trial = q.copy()
                trial[i] -= int(np.sign(q[i]))
                relief = current_sd - score_sd(trial)
                if relief <= 1e-12:
                    continue
                loss = current_mean - mean(trial)
                key = loss / relief
                if best is None or key < best[0]:
                    best = (key, trial)
            if best is None:
                break
            q = best[1]
        return q

    def coordinate_search(start: np.ndarray, limit: float, passes: int = 40) -> np.ndarray:
        q = repair(start, limit)
        best = mean(q)
        for _ in range(passes):
            improved = False
            for i in range(n):
                best_i = q[i]
                trial = q.copy()
                for value in range(-vol[i], vol[i] + 1):
                    trial[i] = value
                    if score_sd(trial) <= limit + 1e-9:
                        value_mean = mean(trial)
                        if value_mean > best + 1e-7:
                            best = value_mean
                            best_i = value
                if best_i != q[i]:
                    q[i] = best_i
                    improved = True
            if not improved:
                break
        return q

    results: list[tuple[float, np.ndarray, float, float]] = []
    previous: list[np.ndarray] = []
    for limit in limits:
        continuous = solve_continuous(limit)
        starts = [
            continuous,
            *previous[-3:],
            np.array([0, 0, 22, 0, 0, 50, 0, 50, 50, -50, -50, 500], dtype=float),
            np.array([0, 0, 0, 0, 0, 0, -50, 50, 50, -50, -50, 500], dtype=float),
        ]
        best_q = None
        best_mean = -math.inf
        for start in starts:
            q = coordinate_search(start, limit)
            q_mean = mean(q)
            if q_mean > best_mean:
                best_q = q
                best_mean = q_mean
        assert best_q is not None
        previous.append(best_q.astype(float))
        results.append((limit, best_q, best_mean, score_sd(best_q)))
    return results


def print_position(q: np.ndarray) -> None:
    for i, qty in enumerate(q):
        if qty != 0:
            print(f"  {'BUY' if qty > 0 else 'SELL':<4} {abs(int(qty)):>4d} {NAMES[i]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prosperity 4 Round 4 manual frontier solver.")
    parser.add_argument("--paths", type=int, default=2_000_000)
    parser.add_argument("--chunk", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=20260515)
    parser.add_argument("--empirical-paths", type=int, default=0)
    parser.add_argument(
        "--limits",
        type=float,
        nargs="*",
        default=[600_000, 400_000, 300_000, 265_000, 230_000, 205_000, 165_000, 100_000, 50_000, 25_000],
    )
    args = parser.parse_args()

    fair, cov = simulate_moments(args.paths, args.chunk, args.seed)
    buy_edge, sell_edge, mean, score_sd = build_math(fair, cov)

    print("Fair values and one-lot edges:")
    for i, name in enumerate(NAMES):
        print(f"{i:2d} {name:<10} fair={fair[i]:.6f} buy_edge={buy_edge[i]:9.2f} sell_edge={sell_edge[i]:9.2f}")

    print("\nEfficient frontier: maximize expected PnL subject to score_sd limit")
    for limit, q, q_mean, q_sd in solve_frontier(fair, cov, args.limits):
        print(f"\nscore_sd <= {limit:,.0f}: mean={q_mean:,.2f}, score_sd={q_sd:,.2f}")
        print("q =", q.tolist())
        print_position(q)
        if args.empirical_paths > 0:
            stats = empirical_score_stats(q.astype(float), args.empirical_paths, args.chunk, args.seed + 1)
            print(
                "  empirical:"
                f" median={stats['median']:,.2f}"
                f" p05={stats['p05']:,.2f}"
                f" p01={stats['p01']:,.2f}"
                f" loss_prob={stats['loss_prob']:.2%}"
            )


if __name__ == "__main__":
    main()
