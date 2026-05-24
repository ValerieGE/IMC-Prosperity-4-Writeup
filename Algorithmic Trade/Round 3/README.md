Round 3 contains two asset classes:

- `HYDROGEL_PACK`: a delta-1 product with position limit 200.
- `VELVETFRUIT_EXTRACT`: a delta-1 product with position limit 200.
- `VELVETFRUIT_EXTRACT_VOUCHER`: 10 European call-like vouchers on `VELVETFRUIT_EXTRACT`, each with position limit 300:
  `VEV_4000`, `VEV_4500`, `VEV_5000`, `VEV_5100`, `VEV_5200`, `VEV_5300`, `VEV_5400`, `VEV_5500`, `VEV_6000`, `VEV_6500`.

The voucher number is the strike. Round 3 live time to expiry is 5 days. Positions are liquidated at the end of the round.

###### HYDROGEL_PACK

- The product is anchored around 10000 and behaves like a stable mean-reverting delta-1 product.
- Short-horizon order book signals are meaningful:
  - L1 imbalance has positive predictive value.
  - Microprice deviation has positive predictive value.
  - Full-depth imbalance is contrarian in the final strategy.
  - Step-to-step mid changes are mean-reverting.
- The strategy often reaches the 200 position limit. In the historical replay it is at the limit for about 80% of steps, but PnL remains high because the fair-value signal is strong enough to justify the inventory exposure.
- Passive queue-fill assumptions are not critical. The strategy remains profitable from same-price queue fill 0.0 to 1.0.

###### VELVETFRUIT_EXTRACT

- The mid price trends upward over the historical days but still has short-horizon mean reversion.
- Daily first-to-last changes are positive on later days, while step-level changes remain noisy and partially mean-reverting.
- Median spread is around 5.
- L1 imbalance has standalone predictive value, but it does not improve the final VELVET delta-1 strategy after EMA, microprice, depth imbalance, and reversion are included.
- Microprice deviation and last mid change are the most useful incremental short-horizon signals.

###### VELVETFRUIT_EXTRACT_VOUCHER

- `VEV_4000` and `VEV_4500` are deep ITM. Their prices are close to intrinsic value, time value is small, spreads are wide, and implied volatility is unstable.
- `VEV_5000` to `VEV_5500` are the main modelable region. Median IV is approximately 0.22 to 0.24, and median delta falls from about 0.94 near `VEV_5000` to about 0.09 near `VEV_5500`.
- `VEV_6000` and `VEV_6500` have mids near the tick floor, often around 0.5, and behave like lottery stubs. Their displayed IV is mostly a tick-size artifact.
- Despite weaker IV reliability at the tails, the best historical trading result uses the full voucher strip. This is because the execution signal is based on relative mispricing versus a common Black-Scholes fair, not on using tail IV as a standalone forecast.
- The best voucher strategy does not delta hedge. Historical hedging reduced PnL because it paid underlying spread and consumed capacity without improving the option edge.

###### Strategy: HYDROGEL_PACK

Fair value:

```text
fair = 10000
fair += -0.5 * (ema - mid), where EMA_ALPHA = 0.005
fair += 1.25 * (microprice - mid)
fair += 8.0 * L1_imbalance
fair += -20.0 * depth_imbalance
fair += -0.8 * last_mid_diff
fair -= position / 30
```

###### Strategy: VELVETFRUIT_EXTRACT

Fair value:

```text
fair = EMA
fair += -0.45 * (EMA - mid), where EMA_ALPHA = 0.065
fair += 0.30 * (microprice - mid)
fair += 0.50 * L1_imbalance
fair += 0.00 * depth_imbalance
fair += -0.25 * last_mid_diff
```

###### Strategy: VELVETFRUIT_EXTRACT_VOUCHER

Use the VELVET order book to build the adjusted underlying price:

```text
S_adj = mid
S_adj += 0.75 * (microprice - mid)
S_adj += 1.0 * L1_imbalance
S_adj += 0.1 * last_mid_diff
```

Use Black-Scholes call pricing with:

```text
live TTE = 5 / 365
historical research TTE = 8/365, 7/365, 6/365 for public days 0, 1, 2
r = 0
default_sigma = 0.233
sigma(5000) = 0.233
sigma(5100) = 0.232
sigma(5200) = 0.233
sigma(5300) = 0.235
sigma(5400) = 0.221
sigma(5500) = 0.239
```

