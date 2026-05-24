Round 2 trades the same two products as Round 1:

- `ASH_COATED_OSMIUM`, position limit `80`
- `INTARIAN_PEPPER_ROOT`, position limit `80`

The new mechanism is a blind one-time Market Access Fee bid. If the submitted `bid()` is in the top 50% of participant bids, the strategy receives 25% additional order-book quotes. Accepted bidders pay the bid amount once; rejected bidders pay nothing. The fee does not change the simulation dynamics. The final submitted value used here is:

```python
def bid(self):
    return 1501
```

This bid ranked about 35% among all players.

###### Data

Round 2 is statistically close to Round 1 for both products. ASH remains a stationary, wide-spread, mean-reverting product. PEPPER remains a linear-trend product with residual microstructure signals. The main Round 2 change is not the price process; it is the value of extra market access.

###### Strategy - ASH_COATED_OSMIUM

ASH is traded as a short-horizon mean-reversion market-making strategy with selective taking.

Fair value:

```text
ema_t = 0.01 * mid_t + 0.99 * ema_{t-1}
mid_diff = mid_t - mid_{t-1}
imbalance = (best_bid_volume - best_ask_volume) / (best_bid_volume + best_ask_volume)
depth_imbalance = (visible_bid_depth - visible_ask_depth) / (visible_bid_depth + visible_ask_depth)
microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / (best_bid_volume + best_ask_volume)

fair = ema_t
fair += 0.15 * (microprice - mid_t)
fair += 0.00 * imbalance
fair += 0.50 * depth_imbalance
fair += -0.35 * mid_diff
fair -= position / 30
```

Order logic:

- Take asks while `ask_price <= fair - 2`.
- Hit bids while `bid_price >= fair + 2`.
- If the spread is at least `5`, post passive quotes one tick inside the book:
  - bid at `min(best_bid + 1, floor(fair))`;
  - ask at `max(best_ask - 1, ceil(fair))`;
  - quote size `12` per side, capped by remaining position capacity.

ASH parameters:

```text
EMA_ALPHA = 0.01
MICRO_COEF = 0.15
IMBALANCE_COEF = 0.0
DEPTH_IMBALANCE_COEF = 0.5
REVERSION_COEF = -0.35
INVENTORY_DIVISOR = 30.0
MAKER_EDGE = 0.0
TAKE_EDGE = 2.0
IMPROVE_TICKS = 1
QUOTE_SIZE = 12
MIN_SPREAD = 5
```

###### Strategy - INTARIAN_PEPPER_ROOT

PEPPER is traded as a linear-trend fair-value market maker with microstructure adjustments. The trend is estimated from the first observed day level rather than hardcoding the day.

Fair value:

```text
trend_base = round((first_mid - first_timestamp / 1000) / 1000) * 1000
linear_fair = trend_base + timestamp / 1000
residual_diff = (mid_t - mid_{t-1}) - (timestamp_t - timestamp_{t-1}) / 1000
imbalance = (best_bid_volume - best_ask_volume) / (best_bid_volume + best_ask_volume)
depth_imbalance = (visible_bid_depth - visible_ask_depth) / (visible_bid_depth + visible_ask_depth)
microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / (best_bid_volume + best_ask_volume)

fair = linear_fair
fair += 1.40 * (microprice - mid_t)
fair += 4.75 * imbalance
fair += 0.25 * depth_imbalance
fair += -0.10 * residual_diff
```

Order logic:

- Do not use explicit aggressive taking. It increased turnover but reduced PnL materially.
- If both sides of the book are present, post passive quotes:
  - bid at `min(best_bid + 2, floor(fair - 1.75))`;
  - ask at `max(best_ask - 2, ceil(fair + 1.75))`;
  - quote size `8`, capped by remaining position capacity.

PEPPER parameters:

```text
MICRO_COEF = 1.4
IMBALANCE_COEF = 4.75
DEPTH_IMBALANCE_COEF = 0.25
REVERSION_COEF = -0.1
MAKER_EDGE = 1.75
IMPROVE_TICKS = 2
QUOTE_SIZE = 8
MIN_SPREAD = 0
USE_TAKE = False
INVENTORY_SKEW = False
```
