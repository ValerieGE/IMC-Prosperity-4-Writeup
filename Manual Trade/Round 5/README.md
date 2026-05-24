#### Problem Type

This is a news-driven portfolio allocation problem.

Participants receive a fixed budget of `1,000,000` XIRECs and allocate percentages across several tradable goods. For each selected product, they also choose a direction: buy or sell. The portfolio is held until the next day.

###### Core Model

Let:

- `B = 1,000,000` be the total budget.
- `p_i` be the allocation fraction for product `i`, where `p_i >= 0`.
- `sum(p_i) <= 1`.
- `d_i = +1` for buy and `d_i = -1` for sell.
- `r_i` be the realized one-day return of product `i`.
- `alpha_i = d_i * E[r_i]` be the expected directional return.

The UI-implied fee for product `i` is:

```text
fee_i = B * p_i^2
```

The expected objective can be written as:

```text
maximize    B * sum(p_i * alpha_i) - B * sum(p_i^2)
subject to  sum(p_i) <= 1
            p_i >= 0
```

This is a quadratic-cost portfolio optimization problem. The fee makes large single-product positions expensive and encourages concentration only when the expected edge is strong.

Ignoring the total-budget constraint, the first-order condition gives:

```text
p_i* = alpha_i / 2
```

###### Information Extraction

The main task is to convert each news article into a product-level expected return.

For each product, classify the news along these dimensions:

- Direction: positive, negative, or neutral.
- Strength: weak, medium, or strong.
- Timing: immediate, delayed, or already priced in.
- Certainty: confirmed event, rumor, forecast, or ambiguous language.
- Market interpretation: obvious consensus trade or subtle contrarian signal.

Typical mapping examples:

- Index inclusion: usually bullish, because passive funds may need to buy.
- Supply disruption: bullish for the affected good, bearish for downstream users.
- Demand shock: bullish if new demand is credible and near term.
- Regulatory issue, safety failure, or production halt: usually bearish.
- Good news that was already expected: weaker than the headline suggests.
- Bad news with limited financial impact: should be sized conservatively.

###### Crowd Component

The final returns are not purely exogenous. The rules state that player submissions can move realized returns within a predefined range around an anchor.

```text
realized_return_i = anchor_i + crowd_adjustment_i
```

If most participants see a product as a strong buy, its realized return may move higher within the allowed range. If most participants sell, it may move lower.
