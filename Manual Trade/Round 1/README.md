#### Problem

Two products are traded in one-off opening auctions:

- `DRYLAND_FLAX`
- `EMBER_MUSHROOM`

For each product, we may submit one buy limit order `(bid_price, quantity)` after all existing orders are already fixed. No later orders arrive.

After the auction, all acquired inventory is immediately sold to the Merchant Guild at a known value:

- `DRYLAND_FLAX`: `30`
- `EMBER_MUSHROOM`: `20 - 0.05 - 0.05 = 19.90`

The task is to choose the order that maximizes auction profit.

###### Auction Rule

For any candidate clearing price `p`:

```text
D(p) = existing buy volume with price >= p
       + our quantity if our bid_price >= p

S(p) = existing sell volume with price <= p

T(p) = min(D(p), S(p))
```

The exchange chooses the clearing price `p*` that maximizes `T(p)`. If multiple prices maximize `T(p)`, the highest price is selected.

All eligible orders trade at `p*`. Allocation follows price priority, then time priority. Because our order is submitted last, all existing orders at the same price have priority over us.

###### Fill Model

Let our order be `(b, q)`.

If `b < p*`, our fill is zero.

Otherwise, the existing buy volume ahead of us is:

```text
A(b) = existing buy volume with price > b
       + existing buy volume with price = b
```

The available sell volume at the clearing price is `S(p*)`, so our fill is:

```text
F(b, q) = min(q, max(0, S(p*) - A(b)))
```

###### Objective

For product value `V`, profit is:

```text
Profit(b, q) = F(b, q) * (V - p*)
```

The optimization problem is:

```text
maximize Profit(b, q)
over bid price b and quantity q
subject to the auction clearing and priority rules above
```

