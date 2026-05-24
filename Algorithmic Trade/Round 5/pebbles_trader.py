from datamodel import Order, TradingState


class Trader:
    PRODUCTS = ("PEBBLES_XS", "PEBBLES_S", "PEBBLES_M", "PEBBLES_L", "PEBBLES_XL")
    ACTIVE_PRODUCTS = ("PEBBLES_XS", "PEBBLES_XL")
    POSITION_LIMIT = 10
    THEORETICAL_SUM = 50000.0

    BASKET_COEF = 0.35
    MICRO_COEF = 0.25
    L1_IMBALANCE_COEF = 6.0
    DEPTH_IMBALANCE_COEF = -5.0
    INVENTORY_DIVISOR = 8.0

    TAKE_EDGE = 4.0
    MAKER_EDGE = 2.0
    IMPROVE_TICKS = 1
    QUOTE_SIZE = 5

    def run(self, state: TradingState):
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
        if len(mids) != len(self.PRODUCTS):
            return result, 0, state.traderData or ""

        basket_deviation = sum(mids.values()) - self.THEORETICAL_SUM

        for product in self.ACTIVE_PRODUCTS:
            book = books[product]
            position = state.position.get(product, 0)
            fair = book["mid"]
            fair -= self.BASKET_COEF * basket_deviation
            fair += self.MICRO_COEF * (book["microprice"] - book["mid"])
            fair += self.L1_IMBALANCE_COEF * book["l1_imbalance"]
            fair += self.DEPTH_IMBALANCE_COEF * book["depth_imbalance"]
            fair -= position / self.INVENTORY_DIVISOR

            orders = self._orders_for_product(product, book, fair, position)
            if orders:
                result[product] = orders

        return result, 0, state.traderData or ""

    def _orders_for_product(self, product: str, book: dict, fair: float, position: int):
        orders = []
        buy_capacity = self.POSITION_LIMIT - position
        sell_capacity = self.POSITION_LIMIT + position

        for ask_price, ask_volume in book["asks"]:
            if ask_price > fair - self.TAKE_EDGE or buy_capacity <= 0:
                break
            quantity = min(buy_capacity, abs(ask_volume))
            if quantity > 0:
                orders.append(Order(product, ask_price, quantity))
                buy_capacity -= quantity

        for bid_price, bid_volume in book["bids"]:
            if bid_price < fair + self.TAKE_EDGE or sell_capacity <= 0:
                break
            quantity = min(sell_capacity, bid_volume)
            if quantity > 0:
                orders.append(Order(product, bid_price, -quantity))
                sell_capacity -= quantity

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        bid_cap = int(fair - self.MAKER_EDGE)
        ask_cap = int(fair + self.MAKER_EDGE + 0.999999)
        bid_quote = min(best_bid + self.IMPROVE_TICKS, bid_cap)
        ask_quote = max(best_ask - self.IMPROVE_TICKS, ask_cap)

        if bid_quote < ask_quote and buy_capacity > 0:
            orders.append(Order(product, bid_quote, min(self.QUOTE_SIZE, buy_capacity)))
        if bid_quote < ask_quote and sell_capacity > 0:
            orders.append(Order(product, ask_quote, -min(self.QUOTE_SIZE, sell_capacity)))

        return orders

    @staticmethod
    def _book_features(order_depth):
        bids = sorted(order_depth.buy_orders.items(), reverse=True)
        asks = sorted(order_depth.sell_orders.items())
        if not bids or not asks:
            return None

        best_bid, best_bid_volume = bids[0]
        best_ask, best_ask_volume = asks[0]
        bid_l1 = max(best_bid_volume, 0)
        ask_l1 = abs(best_ask_volume)
        mid = (best_bid + best_ask) / 2

        l1_depth = bid_l1 + ask_l1
        if l1_depth > 0:
            microprice = (best_ask * bid_l1 + best_bid * ask_l1) / l1_depth
            l1_imbalance = (bid_l1 - ask_l1) / l1_depth
        else:
            microprice = mid
            l1_imbalance = 0.0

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
            "l1_imbalance": l1_imbalance,
            "depth_imbalance": depth_imbalance,
        }
