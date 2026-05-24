Round 1 contains two algorithmic products:

- `ASH_COATED_OSMIUM`, position limit 80.
- `INTARIAN_PEPPER_ROOT`, position limit 80.

`INTARIAN_PEPPER_ROOT` is steady, similar to tutorial `EMERALDS`, while `ASH_COATED_OSMIUM` is more volatile and may follow a hidden pattern.

###### Order Book Quality

Across both products:

- Valid mid prices are available in roughly 99.8% of rows.
- Best bid or best ask is missing in about 3.8% to 4.2% of rows.
- Level 3 is usually missing: about 97% to 99% missing depending on side/product.
- No crossed level-1 book was observed.
- Depth beyond level 1 is sparse, so signals based on total visible depth should be used as secondary adjustments, not as the core fair value.

###### `ASH_COATED_OSMIUM`

Mid-price summary:

| day | first mid | last mid | min | max | mean | std | net change | median spread | mean spread |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| -2 | 10010.0 | 9993.5 | 9979.0 | 10019.0 | 9998.17 | 5.22 | -16.5 | 16 | 16.15 |
| -1 | 10003.0 | 10002.0 | 9982.0 | 10019.0 | 10000.83 | 4.45 | -1.0 | 16 | 16.19 |
| 0 | 10013.0 | 10007.0 | 9977.0 | 10023.0 | 10001.61 | 5.68 | -6.0 | 16 | 16.18 |

Statistics against next-step mid change:

| feature | correlation |
|---|---:|
| L1 imbalance | 0.6455 |
| current mid_diff | -0.4951 |
| total depth imbalance | 0.4060 |
| microprice deviation | 0.2467 |
| bid depth | 0.1853 |
| ask depth | -0.1816 |
| spread | -0.0266 |
| lagged mid_diff | -0.0013 |

- The product is centered near 10000 but is not constant enough for a fixed fair-value strategy.
- L1 imbalance is the strongest short-horizon predictor.
- Mid changes have strong one-step mean reversion.
- Microprice and visible depth imbalance add useful but smaller information.
- Spread is usually wide enough for maker quotes and opportunistic taking.

###### `INTARIAN_PEPPER_ROOT`

Mid-price summary:

| day | first mid | last mid | min | max | mean | std | net change | median spread | mean spread |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| -2 | 9998.5 | 11001.5 | 9998.5 | 11003.0 | 10499.96 | 288.72 | 1003.0 | 12 | 11.99 |
| -1 | 10998.5 | 11998.0 | 10995.0 | 12006.0 | 11500.03 | 288.67 | 999.5 | 13 | 13.01 |
| 0 | 11998.5 | 13000.0 | 11994.0 | 13007.0 | 12500.17 | 288.73 | 1001.5 | 14 | 14.13 |

The dominant structure is a deterministic linear fair value:

```text
fair_base ~= 10000 + (day + 2) * 1000 + timestamp / 1000
```

Residuals around this linear fair are small:

| day | residual mean | residual std | residual min | residual median | residual max |
|---:|---:|---:|---:|---:|---:|
| -2 | -0.006 | 2.010 | -9.2 | 0.0 | 9.1 |
| -1 | 0.004 | 2.221 | -9.9 | 0.0 | 9.9 |
| 0 | -0.010 | 2.360 | -10.7 | 0.0 | 10.6 |

Statistics against next-step mid change:

| feature | correlation |
|---|---:|
| L1 imbalance | 0.6458 |
| current mid_diff | -0.5004 |
| total depth imbalance | 0.3763 |
| microprice deviation | 0.2442 |
| bid depth | 0.1638 |
| ask depth | -0.1499 |
| spread | -0.0294 |
| lagged mid_diff | 0.0065 |

- The linear trend is the primary alpha.
- L1 imbalance, microprice deviation, depth imbalance, and residual one-step reversion are useful fair-value adjustments.
- Explicit aggressive taking is harmful after the linear fair is used.
- Maker-style quote improvement is the best execution layer.
- Inventory skew reduced historical PnL and is disabled.

###### Features

```text
mid = (best_bid + best_ask) / 2
spread = best_ask - best_bid
L1 imbalance = (best_bid_volume - best_ask_volume) / (best_bid_volume + best_ask_volume)
depth imbalance = (total_bid_depth - total_ask_depth) / (total_bid_depth + total_ask_depth)
microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / (best_bid_volume + best_ask_volume)
microprice deviation = microprice - mid
mid_diff = mid - previous_mid
```

For `INTARIAN_PEPPER_ROOT`:

```text
expected_trend_diff = (timestamp - previous_timestamp) / 1000
residual_diff = (mid - previous_mid) - expected_trend_diff
```

###### Final Strategy: `ASH_COATED_OSMIUM`

Fair value:

```text
ema = 0.04 * mid + 0.96 * previous_ema
fair = ema
fair += 0.20 * (microprice - mid)
fair += 0.50 * L1_imbalance
fair += 0.25 * depth_imbalance
fair += -0.25 * mid_diff
fair -= position / 50
```

Parameters:

```text
position_limit = 80
take_edge = 2.0
maker_edge = 0.0
improve_ticks = 1
quote_size = 10
min_spread = 5
```

Execution rules:

1. Buy visible asks at prices `<= fair - take_edge`, capped by remaining long capacity.
2. Sell visible bids at prices `>= fair + take_edge`, capped by remaining short capacity.
3. If both sides of the book exist and spread is at least `min_spread`, submit maker quotes:

```text
bid_cap = floor(fair - maker_edge)
ask_cap = ceil(fair + maker_edge)
bid_quote = min(best_bid + improve_ticks, bid_cap)
ask_quote = max(best_ask - improve_ticks, ask_cap)
```

4. Submit up to `quote_size` on each side if `bid_quote < ask_quote`.

###### Strategy: `INTARIAN_PEPPER_ROOT`

Fair value:

```text
trend_base = round((first_observed_mid - timestamp / 1000) / 1000) * 1000
trend_fair = trend_base + timestamp / 1000

fair = trend_fair
fair += 0.30 * (microprice - mid)
fair += 3.00 * L1_imbalance
fair += 1.00 * depth_imbalance
fair += -0.50 * residual_diff
```

Parameters:

```text
position_limit = 80
maker_edge = 1.75
improve_ticks = 2
quote_size = 8
min_spread = 0
explicit_take = false
inventory_skew = false
```

Execution rules:

1. Do not run an explicit take loop.
2. If both sides of the book exist, submit maker-style quotes:

```text
bid_cap = floor(fair - maker_edge)
ask_cap = ceil(fair + maker_edge)
bid_quote = min(best_bid + improve_ticks, bid_cap)
ask_quote = max(best_ask - improve_ticks, ask_cap)
```

3. Submit up to `quote_size` on each side if `bid_quote < ask_quote`.
4. The improved quote can become marketable in narrow-spread states; this is intentional and was better than a separate explicit take rule.

