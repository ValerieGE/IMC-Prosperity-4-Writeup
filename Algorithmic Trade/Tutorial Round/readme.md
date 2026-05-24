The tutorial round trades two products:

- `EMERALDS`, with position limit `80`
- `TOMATOES`, with position limit `80`

The strategy must decide when to take visible liquidity and when to place passive bid/ask quotes while keeping inventory within the product limits.

###### Data Files

The data capsule contains two days of market history:

- `prices_round_0_day_-2.csv`
- `prices_round_0_day_-1.csv`
- `trades_round_0_day_-2.csv`
- `trades_round_0_day_-1.csv`

The `prices` files are order book snapshots. Each row contains:

```text
day, timestamp, product,
bid_price_1, bid_volume_1, bid_price_2, bid_volume_2, bid_price_3, bid_volume_3,
ask_price_1, ask_volume_1, ask_price_2, ask_volume_2, ask_price_3, ask_volume_3,
mid_price, profit_and_loss
```

The `trades` files contain public market trades:

```text
timestamp, buyer, seller, symbol, currency, price, quantity
```

The price data has 10,000 snapshots per product per day, from timestamp `0` to `999900` in increments of `100`.

###### Data Quality

- No crossed best bid/ask states were found.
- Bid and ask levels are correctly ordered.
- Third-level book fields are often missing because only one or two visible price levels exist at many timestamps.

###### EMERALDS Statistical Features

`EMERALDS` behaves like a fixed fair-value product.

Key statistics:

```text
mid_price values: 9996, 10000, 10004
mean mid_price: approximately 10000
day -2 mid range: 9996 to 10004
day -1 mid range: 9996 to 10004
day -2 net change: 0
day -1 net change: 0
best bid values: 9992 or 10000
best ask values: 10000 or 10008
most common spread: 16
```

There were no historical strict take opportunities of the form `ask < 10000` or `bid > 10000`. Public trade size was at most `8` per timestamp on each aggressive side.

These facts imply:

- The fair value should be fixed at `10000`.
- Most expected profit comes from passive market making, not from taking strict mispricings.
- The normal wide book `9992 x 10008` can be improved to `9993 x 10007`, preserving 7 ticks of edge on each side.
- Fair-value trades at `10000` are useful only to reduce inventory.

###### EMERALDS Strategy

The strategy uses:

```python
FAIR_VALUE = 10000
TAKE_EDGE = 1
MAKER_EDGE = 7
IMPROVE_TICKS = 1
QUOTE_SIZE = 20
CLEAR_AT_FAIR = True
```

Execution order:

1. Take visible liquidity only if it is strictly favorable:
   - buy if `ask <= 9999`
   - sell if `bid >= 10001`
2. If holding inventory, clear it at `10000` when possible:
   - if long and best bid is at least `10000`, sell at `10000`
   - if short and best ask is at most `10000`, buy at `10000`
3. Place passive quotes inside the spread:
   - bid quote: `min(best_bid + 1, 9993)`
   - ask quote: `max(best_ask - 1, 10007)`

###### TOMATOES Statistical Features

`TOMATOES` is not fixed-value. It behaves like a noisy, drifting product with short-term microstructure signals.

Key statistics:

```text
day -2 first mid: 5000.0
day -2 last mid: 5006.5
day -2 mid range: 4988.0 to 5036.0
day -2 mid std: 10.29

day -1 first mid: 5006.0
day -1 last mid: 4957.0
day -1 mid range: 4946.5 to 5011.0
day -1 mid std: 14.58

typical spread: 13 or 14
one-step mid_diff std: about 1.34
lag-1 mid_diff autocorrelation: about -0.41 to -0.43
```

The negative lag-1 autocorrelation is important: after a one-step price increase, the next move tends to partially reverse; after a one-step price decrease, the next move tends to rebound.

Order book imbalance and microprice both have predictive value for the next mid-price change:

```text
L1 imbalance vs next mid change correlation: about 0.31 to 0.34
microprice deviation vs next mid change correlation: about 0.33 to 0.36
```

However, microprice and imbalance use overlapping information. The final total-PnL optimum uses microprice but no separate imbalance term.

###### TOMATOES Fair Value Model

The final total-PnL optimum uses:

```python
fair = mid
fair += 0.5 * (microprice - mid)
fair += -1.25 * last_mid_diff
fair -= position / 30
```

Definitions:

```python
mid = (best_bid + best_ask) / 2

microprice =
    (best_ask * bid_volume + best_bid * ask_volume)
    / (bid_volume + ask_volume)

last_mid_diff = current_mid - previous_mid
```

Interpretation:

- `0.5 * (microprice - mid)` adjusts fair value toward the stronger side of the book.
- `-1.25 * last_mid_diff` exploits the observed short-term reversal.
- `-position / 30` reduces inventory risk by lowering fair value when long and raising it when short.

###### TOMATOES Execution Strategy

The final total-PnL parameter set is:

```python
MICRO_COEF = 0.5
IMBALANCE_COEF = 0.0
REVERSION_COEF = -1.25
INVENTORY_DIVISOR = 30
MAKER_EDGE = 0.25
TAKE_EDGE = 2.0
IMPROVE_TICKS = 1
QUOTE_SIZE = 8
MIN_SPREAD = 0
USE_TAKE = True
```

Execution order:

1. Compute dynamic fair value.
2. Take favorable visible liquidity:
   - buy if `ask <= fair - 2`
   - sell if `bid >= fair + 2`
3. Place passive quotes:
   - bid quote: `min(best_bid + 1, floor(fair - 0.25))`
   - ask quote: `max(best_ask - 1, ceil(fair + 0.25))`
4. Cap all orders by remaining position capacity.
