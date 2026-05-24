#### Problem

We submit two bids for a product with known resale value:

```text
fair_value = 920
```

Each counterparty has a hidden reserve price:

```text
R in {670, 675, 680, ..., 920}
```

The reserve distribution is discrete uniform. Each counterparty can trade at most once. The number of counterparties is unknown, but it only scales total PnL and does not change the optimal bids.

###### Trade Logic

Let:

```text
b1 = first bid
b2 = second bid
670 <= b1 <= b2 <= 920
```

If:

```text
R < b1
```

the first bid executes, with unit PnL:

```text
920 - b1
```

If:

```text
b1 <= R < b2
```

the second bid may execute, with unit PnL:

```text
920 - b2
```

The second bid also depends on the global average second bid:

```text
A = avg_b2
```

If `b2 > A`, there is no penalty. If `b2 <= A`, the second-leg PnL is multiplied by:

```text
((920 - A) / (920 - b2))^3
```

###### Objective

For a fixed assumption `A`, maximize expected PnL per counterparty:

```text
EV(b1, b2 | A)
= P(R < b1) * (920 - b1)
+ P(b1 <= R < b2) * (920 - b2) * penalty(b2, A)
```

Because the reserve grid is small, exact enumeration over integer bids is simple and robust.

###### Crowd Model

The hard part is estimating `avg_b2`.

The solver supports a behavioral prior for other teams' second bids:

```text
mass at one or more consensus peaks
+ decaying right tail above the peak
+ low-extreme random mass
+ high-extreme random mass
+ small background noise
```

This reflects a typical manual-challenge pattern:

- many teams cluster near a visible or AI-suggested value;
- some teams shade slightly above the cluster to beat the average;
- the right tail decays because higher bids reduce margin;
- confused teams may submit random or extreme values.
