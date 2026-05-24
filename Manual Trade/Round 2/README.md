#### Problem

We allocate a fixed budget across three growth pillars:

- `Research`
- `Scale`
- `Speed`

The inputs are integer percentages:

```text
r, s, v in {0, ..., 100}
r + s + v <= 100
```

The score is:

```text
PnL = Research(r) * Scale(s) * SpeedMultiplier(v) - BudgetUsed
```

where:

```text
BudgetUsed = 50,000 * (r + s + v) / 100
```

###### Deterministic Components

Research has diminishing returns:

```text
Research(r) = 200,000 * log(1 + r) / log(101)
```

Scale is linear:

```text
Scale(s) = 7 * s / 100
```

These two components are fully known.

###### Rank-Based Speed

Speed is a relative game. The actual multiplier depends on the final submitted speed distribution across teams.

Ranks are assigned by speed investment:

```text
rank(v) = 1 + number of submitted teams with speed strictly greater than v
```

Tied speeds share the same rank. The highest rank receives `0.9`; the lowest rank receives `0.1`; intermediate ranks are linearly interpolated.

Thus the main uncertainty is not the formula itself, but the crowd distribution of `Speed`.

###### Behavioral Speed Prior

The solver models the opponent speed distribution as:

```text
mass at AI/crowd peak(s)
+ decaying right tail above the peak(s)
+ optional mass at zero
+ small background noise across all speeds
```

This reflects a common manual-challenge pattern:

- many teams cluster around visible or AI-suggested values;
- some teams move slightly to the right to outrank that cluster;
- fewer teams move far to the right.
