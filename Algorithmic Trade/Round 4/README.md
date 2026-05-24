Round 4 trades the same products as Round 3, with counterparty identifiers added to public market trades.

Products and limits:

- `HYDROGEL_PACK`: delta-1 product, position limit 200.
- `VELVETFRUIT_EXTRACT`: delta-1 underlying, position limit 200.
- `VEV_4000`, `VEV_4500`, `VEV_5000`, `VEV_5100`, `VEV_5200`, `VEV_5300`, `VEV_5400`, `VEV_5500`, `VEV_6000`, `VEV_6500`: European call vouchers on `VELVETFRUIT_EXTRACT`, one strike per product, position limit 300 each.

Round 4 final simulation uses `TTE = 4` days for the vouchers. Positions do not carry into the next round and are liquidated by the simulator at the end of the round.

The new information in this round is `buyer` and `seller` in `market_trades`. The strategies use this information only with one-step lag: each decision uses Mark signals stored from prior timestamps, then updates memory with current `market_trades` after orders are created.

##### Data Facts Used

Round 4 historical days 1 and 2 are identical to Round 3 days 1 and 2 if counterparty fields are ignored. Round 4 adds day 3 and Mark identities. This makes the Round 3 price/option model reusable, with Mark flow added as the new Round 4 feature.

Delta-1 summary over 30,000 rows per product:

| product | mean mid | std mid | day moves | median spread | lag-1 mid diff autocorr | corr(L1 imbalance,next mid) | corr(micro dev,next mid) | corr(depth imbalance,next mid) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `HYDROGEL_PACK` | 9994.65 | 34.62 | +57, -1, -7 | 16 | -0.124 | 0.299 | 0.298 | -0.328 |
| `VELVETFRUIT_EXTRACT` | 5247.65 | 18.08 | +20.5, +28, -63.5 | 5 | -0.160 | 0.281 | 0.226 | -0.325 |

Interpretation:

- `HYDROGEL_PACK` remains anchored around 10000 but has meaningful short-term order-book pressure.
- `VELVETFRUIT_EXTRACT` is more trend/regime-sensitive and is the underlying for all vouchers.
- L1 imbalance and microprice are positively predictive for next-step mid changes.
- Full-depth imbalance has negative sign in the data and is useful as a correction term.
- Lag-1 mid differences are negatively autocorrelated in raw data, but the optimized HYDROGEL Round 4 strategy uses a small positive coefficient after Mark flow is included.

Voucher structure:

- `VEV_4000` and `VEV_4500` are deep ITM. Their prices are close to intrinsic value, time value is near zero, spreads are wide, and implied vol is not a reliable standalone signal.
- `VEV_5000` to `VEV_5500` are the main option-pricing region. Median IV is stable around 0.22-0.24.
- `VEV_6000` and `VEV_6500` have mid price fixed at 0.5 and are tick-floor stubs. They are not good for true IV inference, but the backtest shows that keeping the full strip is better than removing them.

Median IV map used in the deployed option model:

| strike | IV |
| ---: | ---: |
| 4000 | 0.785 |
| 4500 | 0.439 |
| 5000 | 0.233 |
| 5100 | 0.232 |
| 5200 | 0.233 |
| 5300 | 0.235 |
| 5400 | 0.221 |
| 5500 | 0.239 |
| 6000 | 0.379 |
| 6500 | 0.573 |

Mark behavior with 1000-step forward edge per unit:

- `HYDROGEL_PACK`: `Mark 14` is strongly positive at about +8.03 per unit. `Mark 38` is strongly negative at about -7.88 per unit. The final strategy uses only lagged `Mark 14` because it explains the same pair flow more robustly.
- `VELVETFRUIT_EXTRACT`: `Mark 01`, `Mark 14`, and `Mark 67` have positive forward edge; `Mark 55`, `Mark 49`, and `Mark 22` have negative edge.
- Vouchers: `Mark 01` is a persistent buyer in OTM/stub vouchers, `Mark 22` is the persistent seller, `Mark 14` is positive in several strikes, and `Mark 38` is negative in the ITM voucher flow.

##### Strategy: `HYDROGEL_PACK`

Model type: anchored market making with order-book pressure, inventory skew, and lagged Mark flow.

Fair value:

```text
fair = 10000
fair += -0.5 * (ema - mid)                 # EMA_ALPHA = 0.005
fair += 1.25 * (microprice - mid)
fair += 13.5 * L1_imbalance
fair += -35.0 * depth_imbalance
fair += 0.4 * last_mid_diff
fair += 0.3 * lagged_mark14_signal
fair -= position / 35
```

Definitions:

- `mid = (best_bid + best_ask) / 2`.
- `microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / (best_bid_volume + best_ask_volume)`.
- `L1_imbalance = (best_bid_volume - best_ask_volume) / (best_bid_volume + best_ask_volume)`.
- `depth_imbalance = (total_bid_depth - total_ask_depth) / (total_bid_depth + total_ask_depth)`, using visible three-level depth.
- `lagged_mark14_signal` is cumulative signed `Mark 14` flow, clipped to `[-30, 30]`. Buy flow is positive, sell flow is negative. The signal is updated after order generation.

Execution:

- Take asks when `ask_price <= fair - 2.5`.
- Take bids when `bid_price >= fair + 2.5`.
- Also quote passively when possible:
  - `bid_quote = min(best_bid + 1, floor(fair - 0.75))`
  - `ask_quote = max(best_ask - 1, ceil(fair + 0.75))`
  - quote size = 8
- Position limit = 200.

##### Strategy 2: `VELVETFRUIT_EXTRACT` + Vouchers

Model type: dynamic underlying fair for `VELVETFRUIT_EXTRACT`, Black-Scholes voucher fair value, and lagged counterparty flow.

###### `VELVETFRUIT_EXTRACT`

Fair value:

```text
fair = ema
fair += -0.35 * (ema - mid)                # EMA_ALPHA = 0.075
fair += 0.15 * (microprice - mid)
fair += -0.25 * depth_imbalance
fair += -0.25 * last_mid_diff
fair += 0.10 * lagged_velvet_mark_signal
```

`lagged_velvet_mark_signal` uses these signed weights:

```text
Mark 01: +1.00
Mark 14: +0.75
Mark 67: +0.50
Mark 55: -1.00
Mark 49: -0.50
Mark 22: -0.25
```

The signal has no decay (`decay = 0`) and is clipped to `[-20, 20]`.

Execution:

- Take asks when `ask_price <= fair - 1.5`.
- Take bids when `bid_price >= fair + 1.5`.
- Passive quoting:
  - `bid_quote = min(best_bid, floor(fair - 0.75))`
  - `ask_quote = max(best_ask, ceil(fair + 0.75))`
  - `improve_ticks = 0`
  - quote size = 8
- Position limit = 200.

###### Vouchers

Adjusted underlying used for option pricing:

```text
S_adj = VELVET_mid
S_adj += 1.25 * (VELVET_microprice - VELVET_mid)
S_adj += 3.5 * VELVET_L1_imbalance
S_adj += -0.25 * VELVET_last_mid_diff
```

Base fair value:

```text
voucher_fair = BlackScholesCall(S_adj, strike, TTE = 4 / 365, strike_IV)
voucher_fair += 0.16 * lagged_option_mark_signal
```

`lagged_option_mark_signal` uses these signed weights per voucher:

```text
Mark 01: +1.00
Mark 14: +0.75
Mark 22: -0.75
Mark 38: -0.50
```

The option Mark signal uses `decay = 0.90`, is clipped to `[-20, 20]`, and is updated after order generation.

Execution:

- Trade the full voucher strip from `VEV_4000` to `VEV_6500`.
- Take asks when `ask_price <= fair - 1.0`.
- Take bids when `bid_price >= fair + 1.0`.
- Passive quoting:
  - `bid_quote = min(best_bid + 1, floor(fair))`
  - `ask_quote = max(best_ask - 1, ceil(fair))`
  - `maker_edge = 0`
  - quote size = 5
- Per-voucher position limit = 300.
- No delta hedge is used. Tested hedge ratios did not improve PnL.
