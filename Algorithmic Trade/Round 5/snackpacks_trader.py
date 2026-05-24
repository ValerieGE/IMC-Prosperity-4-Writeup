import json
import math

from datamodel import Order, TradingState


class Trader:
    PRODUCTS = (
        "SNACKPACK_CHOCOLATE",
        "SNACKPACK_VANILLA",
        "SNACKPACK_PISTACHIO",
        "SNACKPACK_RASPBERRY",
        "SNACKPACK_STRAWBERRY",
    )

    POSITION_LIMIT = 10

    PAIR_A = "SNACKPACK_PISTACHIO"
    PAIR_B = "SNACKPACK_STRAWBERRY"
    PAIR_TARGET = 20202.452417
    PAIR_COEF = 0.05

    MICRO_COEF = 1.5
    DEPTH_IMBALANCE_COEF = -8.0
    REVERSION_COEF = -0.5
    INVENTORY_DIVISOR = 30.0

    TAKE_EDGE = 5.0
    MAKER_EDGE = 0.0
    IMPROVE_TICKS = 1
    QUOTE_SIZE = 4

    def run(self, state: TradingState):
        previous_mids = self._load_previous_mids(state.traderData)
        books = {}
        mids = {}

        for product in self.PRODUCTS:
            order_depth = state.order_depths.get(product)
            if order_depth is None:
                continue
            book = self._book_features(order_depth)
            if book is None:
                continue
            books[product] = book
            mids[product] = book["mid"]

        result = {}
        pair_residual = None
        if self.PAIR_A in mids and self.PAIR_B in mids:
            pair_residual = mids[self.PAIR_A] + mids[self.PAIR_B] - self.PAIR_TARGET

        for product in self.PRODUCTS:
            book = books.get(product)
            if book is None:
                continue

            position = state.position.get(product, 0)
            last_mid_diff = book["mid"] - previous_mids.get(product, book["mid"])

            fair = book["mid"]
            if pair_residual is not None and product in (self.PAIR_A, self.PAIR_B):
                fair -= self.PAIR_COEF * pair_residual
            fair += self.MICRO_COEF * (book["microprice"] - book["mid"])
            fair += self.DEPTH_IMBALANCE_COEF * book["depth_imbalance"]
            fair += self.REVERSION_COEF * last_mid_diff
            fair -= position / self.INVENTORY_DIVISOR

            orders = self._orders_for_product(product, book, fair, position)
            if orders:
                result[product] = orders

        trader_data = json.dumps({"previous_mids": mids}, separators=(",", ":"))
        return result, 0, trader_data

    def _orders_for_product(self, product: str, book: dict, fair: float, position: int):
        orders = []
        buy_capacity = self.POSITION_LIMIT - position
        sell_capacity = self.POSITION_LIMIT + position

        for ask_price, ask_volume in book["asks"]:
            if buy_capacity <= 0 or ask_price > fair - self.TAKE_EDGE:
                break
            quantity = min(buy_capacity, abs(ask_volume))
            if quantity > 0:
                orders.append(Order(product, ask_price, quantity))
                buy_capacity -= quantity

        for bid_price, bid_volume in book["bids"]:
            if sell_capacity <= 0 or bid_price < fair + self.TAKE_EDGE:
                break
            quantity = min(sell_capacity, bid_volume)
            if quantity > 0:
                orders.append(Order(product, bid_price, -quantity))
                sell_capacity -= quantity

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        bid_cap = math.floor(fair - self.MAKER_EDGE)
        ask_cap = math.ceil(fair + self.MAKER_EDGE)
        bid_quote = min(best_bid + self.IMPROVE_TICKS, bid_cap)
        ask_quote = max(best_ask - self.IMPROVE_TICKS, ask_cap)

        if bid_quote < ask_quote:
            if buy_capacity > 0:
                orders.append(Order(product, int(bid_quote), min(self.QUOTE_SIZE, buy_capacity)))
            if sell_capacity > 0:
                orders.append(Order(product, int(ask_quote), -min(self.QUOTE_SIZE, sell_capacity)))

        return orders

    @staticmethod
    def _book_features(order_depth):
        bids = sorted(order_depth.buy_orders.items(), reverse=True)
        asks = sorted(order_depth.sell_orders.items())
        if not bids or not asks:
            return None

        best_bid, best_bid_volume = bids[0]
        best_ask, best_ask_volume = asks[0]
        best_bid_volume = max(best_bid_volume, 0)
        best_ask_volume = abs(best_ask_volume)
        mid = (best_bid + best_ask) / 2

        l1_depth = best_bid_volume + best_ask_volume
        if l1_depth > 0:
            microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / l1_depth
        else:
            microprice = mid

        total_bid_depth = sum(max(volume, 0) for _, volume in bids)
        total_ask_depth = sum(abs(volume) for _, volume in asks)
        total_depth = total_bid_depth + total_ask_depth
        depth_imbalance = (total_bid_depth - total_ask_depth) / total_depth if total_depth else 0.0

        return {
            "bids": bids,
            "asks": asks,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "mid": mid,
            "microprice": microprice,
            "depth_imbalance": depth_imbalance,
        }

    @staticmethod
    def _load_previous_mids(trader_data: str):
        if not trader_data:
            return {}
        try:
            payload = json.loads(trader_data)
        except (TypeError, ValueError):
            return {}
        previous_mids = payload.get("previous_mids", {})
        if not isinstance(previous_mids, dict):
            return {}
        return {str(product): float(mid) for product, mid in previous_mids.items()}
