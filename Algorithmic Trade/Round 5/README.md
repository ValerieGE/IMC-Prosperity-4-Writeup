Round 5 replaces all previous products with 50 new products. The products are split into 10 groups of 5 products each. Only these 50 products are tradable in this round. Every product has an independent position limit of 10 units.

###### Common Data Model

All strategies use the three available historical days for Round 5. For every product and timestamp, the strategy reads the visible order book and derives:

- `mid = (best_bid + best_ask) / 2`
- `microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / (best_bid_volume + best_ask_volume)`
- `l1_imbalance = (best_bid_volume - best_ask_volume) / (best_bid_volume + best_ask_volume)`
- `depth_imbalance = (total_visible_bid_depth - total_visible_ask_depth) / (total_visible_bid_depth + total_visible_ask_depth)`
- `last_mid_diff = current_mid - previous_mid`

Order generation follows the same template unless stated otherwise:

1. Estimate a product fair value from mid, basket/pair residuals, microstructure signals, lagged return, and inventory skew.
2. Take liquidity when the best ask is below `fair - take_edge`, or when the best bid is above `fair + take_edge`.
3. Make liquidity by improving the best bid or ask by one tick, capped by `floor(fair - maker_edge)` and `ceil(fair + maker_edge)`.
4. Respect the position limit of 10 for every product.

##### Group Strategies

###### 1. Galaxy Sounds Recorders

Products:
`GALAXY_SOUNDS_DARK_MATTER`, `GALAXY_SOUNDS_BLACK_HOLES`, `GALAXY_SOUNDS_PLANETARY_RINGS`, `GALAXY_SOUNDS_SOLAR_WINDS`, `GALAXY_SOUNDS_SOLAR_FLAMES`.

Statistics:

- The group has weak cross-product structure. Synthetic fair validation had poor out-of-sample fit.
- Median spreads are wide, around 13 to 14 ticks.
- Useful product-level microstructure signals exist, especially L1 imbalance, microprice deviation, and depth imbalance.
- The best active subset excludes `DARK_MATTER` and `SOLAR_FLAMES`.

Strategy:

- Trade `BLACK_HOLES`, `PLANETARY_RINGS`, and `SOLAR_WINDS`.
- Fair value:
  `fair = mid + 1.0 * (microprice - mid) + 7.0 * l1_imbalance + 1.0 * depth_imbalance - 0.175 * last_mid_diff`.
- No inventory skew.

###### 2. Vertical Sleeping Pods

Products:
`SLEEP_POD_SUEDE`, `SLEEP_POD_LAMB_WOOL`, `SLEEP_POD_POLYESTER`, `SLEEP_POD_NYLON`, `SLEEP_POD_COTTON`.

Statistics:

- Moderate group fit, but residuals are too wide for a pure basket strategy.
- `LAMB_WOOL` reduces PnL and is excluded.
- Microprice and L1 imbalance matter; depth imbalance does not improve the final model.
- A stronger negative lag reversion term improves all-day robustness.

Strategy:

- Trade `SUEDE`, `POLYESTER`, `NYLON`, and `COTTON`.
- Fair value:
  `fair = mid + 0.5 * (microprice - mid) + 6.0 * l1_imbalance - 0.225 * last_mid_diff`
- No inventory skew.

###### 3. Organic Microchips

Products:
`MICROCHIP_CIRCLE`, `MICROCHIP_OVAL`, `MICROCHIP_SQUARE`, `MICROCHIP_RECTANGLE`, `MICROCHIP_TRIANGLE`.

Statistics:

- Volatility is high, especially for `MICROCHIP_OVAL` and `MICROCHIP_SQUARE`.
- Cross-sectional fit is high in-sample but unstable out-of-sample, so no strong basket trade is used.
- L1 imbalance and depth imbalance are useful, with depth imbalance entering negatively.
- Inventory skew improves results and was boundary-tested at 30, 60, 90, and 120.

Strategy:

- Trade all 5 products.
- Fair value:
  `fair = mid + 0.25 * (microprice - mid) + 6.0 * l1_imbalance - 8.0 * depth_imbalance - position / 60.0`.

###### 4. Purification Pebbles

Products:
`PEBBLES_XS`, `PEBBLES_S`, `PEBBLES_M`, `PEBBLES_L`, `PEBBLES_XL`.

Key statistics:

- The five-product mid sum is nearly constant around 50000.
- Basket summary: mean 49999.9, standard deviation 2.8, range 35.
- This is the cleanest structural relationship in Round 5.
- Final subset search found the best realized PnL from trading only `PEBBLES_XS` and `PEBBLES_XL`, while still observing all five products to compute the basket deviation.

Strategy:

- Observe all five products, trade only `PEBBLES_XS` and `PEBBLES_XL`.
- Basket deviation:
  `basket_deviation = sum(all_five_mids) - 50000`
- Fair value:
  `fair = mid - 0.35 * basket_deviation + 0.25 * (microprice - mid) + 6.0 * l1_imbalance - 5.0 * depth_imbalance - position / 8.0`.

###### 5. Domestic Robots

Products:
`ROBOT_VACUUMING`, `ROBOT_MOPPING`, `ROBOT_DISHES`, `ROBOT_LAUNDRY`, `ROBOT_IRONING`.

Statistics:

- Strongest single-product short-term mean reversion in the data.
- `ROBOT_DISHES` lag-1 mid-diff autocorrelation is about -0.232.
- `ROBOT_IRONING` lag-1 mid-diff autocorrelation is about -0.125.
- Day 4 PnL is unusually large, so this strategy has higher regime risk despite high total PnL.
- The selected active subset is `DISHES`, `LAUNDRY`, and `IRONING`.

Strategy:

- Observe all five products, trade `ROBOT_DISHES`, `ROBOT_LAUNDRY`, and `ROBOT_IRONING`.
- Pair residual on `ROBOT_MOPPING + ROBOT_LAUNDRY`:
  `pair_residual = mid[MOPPING] + mid[LAUNDRY] - (20922.974933 - 100.0)`
- Apply `0.1 * pair_residual` only to `ROBOT_LAUNDRY`.
- Fair value:
  `fair = mid - 0.1 * pair_residual_if_laundry - 2.0 * depth_imbalance - 0.1 * last_mid_diff`.

###### 6. UV-Visors

Products:
`UV_VISOR_YELLOW`, `UV_VISOR_AMBER`, `UV_VISOR_ORANGE`, `UV_VISOR_RED`, `UV_VISOR_MAGENTA`.

Statistics:

- Microprice, L1 imbalance, and depth imbalance all have useful short-horizon information.
- `MAGENTA` lowers PnL and is excluded.
- Inventory skew reduced PnL.
- Queue assumptions do not affect the final PnL materially, which indicates that returns mainly come from clear take/make opportunities rather than same-price queue priority.

Strategy:

- Trade `YELLOW`, `AMBER`, `ORANGE`, and `RED`.
- Fair value:
  `fair = mid + 0.75 * (microprice - mid) + 7.0 * l1_imbalance - 8.0 * depth_imbalance - 0.025 * last_mid_diff`.
- No inventory skew.

###### 7. Instant Translators

Products:
`TRANSLATOR_SPACE_GRAY`, `TRANSLATOR_ASTRO_BLACK`, `TRANSLATOR_ECLIPSE_CHARCOAL`, `TRANSLATOR_GRAPHITE_MIST`, `TRANSLATOR_VOID_BLUE`.

Statistics:

- Weak to moderate group structure.
- All five products contribute to total PnL.
- Depth imbalance is useful but must be strong and negative.
- Day 4 is weak, so this group has higher stability risk than the top structural groups.

Strategy:

- Trade all 5 products.
- Fair value:
  `fair = mid + 1.0 * (microprice - mid) + 6.0 * l1_imbalance - 9.0 * depth_imbalance - 0.2 * last_mid_diff - position / 60.0`.

###### 8. Construction Panels

Products:
`PANEL_1X2`, `PANEL_2X2`, `PANEL_1X4`, `PANEL_2X4`, `PANEL_4X4`.

Statistics:

- No strong take-side alpha.
- Microprice, L1 imbalance, and depth imbalance do not improve the final result.
- A mild one-step reversion term is useful.
- Active subset search selects `PANEL_1X4`, `PANEL_2X2`, and `PANEL_2X4`.

Strategy:

- Pure passive market making on `PANEL_1X4`, `PANEL_2X2`, and `PANEL_2X4`.
- Fair value:
  `fair = mid - 0.025 * last_mid_diff`.
- No take orders.

###### 9. Liquid Breath Oxygen Shakes

Products:
`OXYGEN_SHAKE_MORNING_BREATH`, `OXYGEN_SHAKE_EVENING_BREATH`, `OXYGEN_SHAKE_MINT`, `OXYGEN_SHAKE_CHOCOLATE`, `OXYGEN_SHAKE_GARLIC`.

Statistics:

- `OXYGEN_SHAKE_EVENING_BREATH` has strong negative lag-1 autocorrelation, about -0.123.
- `OXYGEN_SHAKE_CHOCOLATE` also has negative lag-1 autocorrelation, about -0.089.
- All five products improve the final PnL; `MINT` must be included.
- Positive depth imbalance coefficient is better than zero or negative values.

Strategy:

- Trade all 5 products.
- Fair value:
  `fair = mid + 1.0 * (microprice - mid) + 7.0 * l1_imbalance + 1.0 * depth_imbalance - 0.225 * last_mid_diff - position / 16.0`.

###### 10. Protein Snack Packs

Products:
`SNACKPACK_CHOCOLATE`, `SNACKPACK_VANILLA`, `SNACKPACK_PISTACHIO`, `SNACKPACK_STRAWBERRY`, `SNACKPACK_RASPBERRY`.

Statistics:

- The raw EDA shows a strong negative relationship between `CHOCOLATE` and `VANILLA`: level correlation about -0.926 and mid-diff correlation about -0.916.
- The final full-strategy search selected a smaller `PISTACHIO + STRAWBERRY` residual adjustment because it interacted better with the microstructure and execution model.
- All five products are traded.
- Depth imbalance and lag reversion are important; L1 imbalance was not used in the final model.

Strategy:

- Trade all 5 products.
- Pair residual:
  `pair_residual = mid[PISTACHIO] + mid[STRAWBERRY] - 20202.452417`
- Apply `PAIR_COEF = 0.05` to `PISTACHIO` and `STRAWBERRY`.
- Fair value:
  `fair = mid - 0.05 * pair_residual_if_pair_member + 1.5 * (microprice - mid) - 8.0 * depth_imbalance - 0.5 * last_mid_diff - position / 30.0`.
