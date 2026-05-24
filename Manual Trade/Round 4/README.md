#### Problem

You trade a static portfolio of `AETHER_CRYSTAL` (`AC`), vanilla options, and exotic derivatives. All orders are submitted once at the start of the round and held until expiry. There is no continuous trading, no dynamic hedging, and no relationship to earlier rounds.

The final score is the average PnL across 100 simulated paths of the underlying. Every listed contract has contract size `3000`, so per-unit option PnL is multiplied by `3000`.

###### Market Model

The underlying starts at:

```text
S0 = 50
```

It follows discrete-time Geometric Brownian Motion under zero risk-neutral drift:

```text
S_{t+dt} = S_t * exp((-0.5 * sigma^2) * dt + sigma * sqrt(dt) * Z)
```

with:

```text
sigma = 2.51
trading_days_per_year = 252
steps_per_day = 4
steps_per_year = 1008
dt = 1 / 1008
```

Time conversion:

```text
2 weeks = 10 trading days = 40 steps
3 weeks = 15 trading days = 60 steps
```

Barrier monitoring is discrete only. A knock-out event can happen only at simulated grid points, not between steps.

###### Available Contracts

| Symbol | Type | Expiry | Strike / Rule | Bid | Ask | Max volume |
|---|---|---:|---|---:|---:|---:|
| `AC` | Underlying | 3w mark | `S_T` | `49.975` | `50.025` | `200` |
| `AC_50_P` | Put | 3w | `K = 50` | `12.00` | `12.05` | `50` |
| `AC_50_C` | Call | 3w | `K = 50` | `12.00` | `12.05` | `50` |
| `AC_35_P` | Put | 3w | `K = 35` | `4.33` | `4.35` | `50` |
| `AC_40_P` | Put | 3w | `K = 40` | `6.50` | `6.55` | `50` |
| `AC_45_P` | Put | 3w | `K = 45` | `9.05` | `9.10` | `50` |
| `AC_60_C` | Call | 3w | `K = 60` | `8.80` | `8.85` | `50` |
| `AC_50_P_2` | Put | 2w | `K = 50` | `9.70` | `9.75` | `50` |
| `AC_50_C_2` | Call | 2w | `K = 50` | `9.70` | `9.75` | `50` |
| `AC_50_CO` | Chooser | choose 2w, expire 3w | choose call if `S_2 >= 50`, else put | `22.20` | `22.30` | `50` |
| `AC_40_BP` | Binary put | 3w | pays `10` if `S_T < 40` | `5.00` | `5.10` | `50` |
| `AC_45_KO` | Knock-out put | 3w | put `K = 45`, barrier `35` | `0.150` | `0.175` | `500` |

###### Payoff Model

For one simulated path:

```text
AC payoff          = S_T
Call payoff        = max(S_T - K, 0)
Put payoff         = max(K - S_T, 0)
Binary put payoff  = 10 if S_T < 40 else 0
Knock-out put      = max(45 - S_T, 0) if min_path >= 35 else 0
Chooser payoff     = max(S_T - 50, 0) if S_2 >= 50 else max(50 - S_T, 0)
```

For signed integer position `q_i`:

```text
q_i > 0  means buy q_i contracts at ask
q_i < 0  means sell |q_i| contracts at bid
```

One-path portfolio PnL is:

```text
PNL(path, q) = 3000 * sum_i q_i * (payoff_i(path) - execution_price_i)
```

The official score is:

```text
score(q) = average of PNL(path, q) across 100 independent paths
```

###### Pricing

The solver prices contracts under the official model:

- Underlying fair value: `50`
- Vanilla calls and puts: Black-Scholes with `r = 0`, `sigma = 2.51`, and official year fractions
- Binary put: closed-form digital payoff probability under GBM
- Chooser: static decomposition

For the at-the-money chooser:

```text
Chooser = 3-week ATM call + 2-week ATM put
```

The knock-out put is path-dependent and discretely monitored, so the solver estimates its fair value by Monte Carlo on the official grid.

The solver also estimates the full payoff covariance matrix by Monte Carlo. This is needed because many individually positive-EV trades are strongly correlated and can create large left-tail risk.

###### Optimization

Pure expected-value maximization produces a high-EV but very risky portfolio. Strong public post-round writeups show that competitive solutions accepted meaningful left-tail risk, but did not maximize naked EV blindly.

The solver therefore computes an efficient frontier:

```text
maximize    E[PNL(q)]
subject to  score_sd(q) <= risk_limit
            q_i is integer
            -max_volume_i <= q_i <= max_volume_i
```

where:

```text
score_sd(q) = Std[one-path PNL(q)] / sqrt(100)
```

This is the standard deviation of the official 100-path average score.

###### Algorithm

The implemented algorithm is:

1. Compute analytic fair values for all non-path-dependent products.
2. Simulate antithetic GBM paths on the official 60-step grid.
3. Compute the payoff matrix for all products on every path.
4. Use the simulated payoff matrix to estimate:
   - knock-out put fair value
   - payoff covariance matrix
5. For each requested risk limit:
   - solve a continuous relaxation with separate long and short variables
   - round to integer positions
   - repair any risk-limit violation by removing the lowest mean-per-risk positions
   - run coordinate search over all integer quantities
6. Report the integer portfolio with the highest expected PnL under the risk limit.

The public strong-team portfolios are used only as sanity checks, not as constraints. The recommended portfolio below is produced by the optimizer.

###### Frontier Examples

| Risk limit | Expected PnL | Score std | p05 | Loss probability |
|---:|---:|---:|---:|---:|
| `600k` | `164,696` | `588,857` | `-854,915` | `36.8%` |
| `300k` | `162,140` | `299,911` | `-323,594` | `29.2%` |
| `265k` | `160,242` | `264,814` | `-258,386` | `27.3%` |
| `230k` | `154,360` | `229,936` | `-211,593` | `25.4%` |
| `205k` | `148,303` | `204,955` | `-172,032` | `23.3%` |
| `165k` | `131,065` | `164,979` | `-129,368` | `20.8%` |
| `50k` | `61,328` | `49,932` | `-17,672` | `10.5%` |
| `25k` | `43,422` | `24,942` | `3,309` | `3.7%` |
