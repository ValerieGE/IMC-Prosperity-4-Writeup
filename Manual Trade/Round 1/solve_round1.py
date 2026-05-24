from __future__ import annotations

from dataclasses import dataclass
from math import isclose
from typing import Iterable


UNIT = 1_000


@dataclass(frozen=True)
class Product:
    symbol: str
    bids: dict[int, int]
    asks: dict[int, int]
    liquidation_value: float
    buy_fee: float = 0.0
    sell_fee: float = 0.0

    @property
    def net_value(self) -> float:
        return self.liquidation_value - self.buy_fee - self.sell_fee

    @property
    def total_ask_volume(self) -> int:
        return sum(self.asks.values())

    @property
    def min_tick(self) -> int:
        return min((*self.bids.keys(), *self.asks.keys()))

    @property
    def max_existing_bid(self) -> int:
        return max(self.bids)


@dataclass(frozen=True)
class Order:
    bid_price: int
    quantity: int


@dataclass(frozen=True)
class Evaluation:
    order: Order
    clearing_price: int
    total_traded: int
    fill: int
    profit: float


PRODUCTS: tuple[Product, ...] = (
    Product(
        symbol="DRYLAND_FLAX",
        bids={30: 30 * UNIT, 29: 5 * UNIT, 28: 12 * UNIT, 27: 28 * UNIT},
        asks={28: 40 * UNIT, 31: 20 * UNIT, 32: 20 * UNIT, 33: 30 * UNIT},
        liquidation_value=30.0,
    ),
    Product(
        symbol="EMBER_MUSHROOM",
        bids={
            20: 43 * UNIT,
            19: 17 * UNIT,
            18: 6 * UNIT,
            17: 5 * UNIT,
            16: 10 * UNIT,
            15: 5 * UNIT,
            14: 10 * UNIT,
            13: 7 * UNIT,
        },
        asks={
            12: 20 * UNIT,
            13: 25 * UNIT,
            14: 35 * UNIT,
            15: 6 * UNIT,
            16: 5 * UNIT,
            17: 0,
            18: 10 * UNIT,
            19: 12 * UNIT,
        },
        liquidation_value=20.0,
        buy_fee=0.05,
        sell_fee=0.05,
    ),
)


def cumulative_bid(product: Product, price: int, order: Order) -> int:
    existing = sum(volume for level, volume in product.bids.items() if level >= price)
    own = order.quantity if order.bid_price >= price else 0
    return existing + own


def cumulative_ask(product: Product, price: int) -> int:
    return sum(volume for level, volume in product.asks.items() if level <= price)


def price_grid(product: Product, order: Order) -> range:
    low = min(product.min_tick, order.bid_price)
    high = max(max(product.asks), product.max_existing_bid, order.bid_price)
    return range(low, high + 1)


def clear_auction(product: Product, order: Order) -> tuple[int, int]:
    best_price = product.min_tick
    best_volume = -1

    for price in price_grid(product, order):
        traded = min(
            cumulative_bid(product, price, order),
            cumulative_ask(product, price),
        )
        if traded > best_volume or (traded == best_volume and price > best_price):
            best_price = price
            best_volume = traded

    return best_price, best_volume


def own_fill(product: Product, order: Order, clearing_price: int) -> int:
    if order.bid_price < clearing_price or order.quantity <= 0:
        return 0

    existing_ahead = sum(
        volume
        for level, volume in product.bids.items()
        if level > order.bid_price or level == order.bid_price
    )
    available_to_us = cumulative_ask(product, clearing_price) - existing_ahead
    return min(order.quantity, max(0, available_to_us))


def evaluate(product: Product, order: Order) -> Evaluation:
    clearing_price, total_traded = clear_auction(product, order)
    fill = own_fill(product, order, clearing_price)
    profit = fill * (product.net_value - clearing_price)
    return Evaluation(order, clearing_price, total_traded, fill, profit)


def candidate_bid_prices(product: Product) -> Iterable[int]:
    # Bidding one tick above the best existing bid is enough to gain top priority.
    return range(product.min_tick, product.max_existing_bid + 2)


def candidate_quantities(product: Product, step: int) -> Iterable[int]:
    return range(0, product.total_ask_volume + 1, step)


def is_better(candidate: Evaluation, incumbent: Evaluation | None) -> bool:
    if incumbent is None:
        return True
    if not isclose(candidate.profit, incumbent.profit):
        return candidate.profit > incumbent.profit

    # Prefer less aggressive equivalent orders.
    return (
        candidate.clearing_price,
        candidate.order.bid_price,
        candidate.order.quantity,
    ) < (
        incumbent.clearing_price,
        incumbent.order.bid_price,
        incumbent.order.quantity,
    )


def solve(product: Product, *, quantity_step: int = 1) -> Evaluation:
    best: Evaluation | None = None

    for bid_price in candidate_bid_prices(product):
        for quantity in candidate_quantities(product, quantity_step):
            current = evaluate(product, Order(bid_price, quantity))
            if is_better(current, best):
                best = current

    assert best is not None
    return best


def fmt_volume(volume: int) -> str:
    return f"{volume // UNIT}k" if volume % UNIT == 0 else f"{volume:,}"


def print_solution(product: Product, result: Evaluation) -> None:
    print(product.symbol)
    print(f"  bid_price      = {result.order.bid_price}")
    print(f"  quantity       = {fmt_volume(result.order.quantity)}")
    print(f"  clearing_price = {result.clearing_price}")
    print(f"  total_traded   = {fmt_volume(result.total_traded)}")
    print(f"  fill           = {fmt_volume(result.fill)}")
    print(f"  profit         = {result.profit:,.2f}")
    print()


def main() -> None:
    for label, step in (("exact quantities", 1), ("whole-k quantities", UNIT)):
        print(label)
        print("-" * len(label))
        for product in PRODUCTS:
            print_solution(product, solve(product, quantity_step=step))


if __name__ == "__main__":
    main()
