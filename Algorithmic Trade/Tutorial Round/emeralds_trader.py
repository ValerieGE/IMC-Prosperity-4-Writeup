from datamodel import Order, TradingState


class Trader:
    PRODUCT = "EMERALDS"
    FAIR_VALUE = 10_000
    POSITION_LIMIT = 80

    TAKE_EDGE = 1
    MAKER_EDGE = 7
    IMPROVE_TICKS = 1
    QUOTE_SIZE = 20

    def run(self, state: TradingState):
        result = {}
        orders = []

        order_depth = state.order_depths.get(self.PRODUCT)
        if order_depth is None:
            return result, 0, ""

        position = state.position.get(self.PRODUCT, 0)
        buy_capacity = self.POSITION_LIMIT - position
        sell_capacity = self.POSITION_LIMIT + position

        sorted_bids = sorted(order_depth.buy_orders.items(), reverse=True)
        sorted_asks = sorted(order_depth.sell_orders.items())

        for ask_price, ask_volume in sorted_asks:
            if ask_price > self.FAIR_VALUE - self.TAKE_EDGE or buy_capacity <= 0:
                break
            quantity = min(buy_capacity, abs(ask_volume))
            orders.append(Order(self.PRODUCT, ask_price, quantity))
            buy_capacity -= quantity

        for bid_price, bid_volume in sorted_bids:
            if bid_price < self.FAIR_VALUE + self.TAKE_EDGE or sell_capacity <= 0:
                break
            quantity = min(sell_capacity, bid_volume)
            orders.append(Order(self.PRODUCT, bid_price, -quantity))
            sell_capacity -= quantity

        if position > 0 and sorted_bids and sorted_bids[0][0] >= self.FAIR_VALUE and sell_capacity > 0:
            quantity = min(position, sell_capacity)
            orders.append(Order(self.PRODUCT, self.FAIR_VALUE, -quantity))
            sell_capacity -= quantity

        if position < 0 and sorted_asks and sorted_asks[0][0] <= self.FAIR_VALUE and buy_capacity > 0:
            quantity = min(-position, buy_capacity)
            orders.append(Order(self.PRODUCT, self.FAIR_VALUE, quantity))
            buy_capacity -= quantity

        if sorted_bids and sorted_asks:
            best_bid = sorted_bids[0][0]
            best_ask = sorted_asks[0][0]
            bid_quote = min(best_bid + self.IMPROVE_TICKS, self.FAIR_VALUE - self.MAKER_EDGE)
            ask_quote = max(best_ask - self.IMPROVE_TICKS, self.FAIR_VALUE + self.MAKER_EDGE)

            if bid_quote < self.FAIR_VALUE and buy_capacity > 0:
                quantity = min(self.QUOTE_SIZE, buy_capacity)
                orders.append(Order(self.PRODUCT, bid_quote, quantity))

            if ask_quote > self.FAIR_VALUE and sell_capacity > 0:
                quantity = min(self.QUOTE_SIZE, sell_capacity)
                orders.append(Order(self.PRODUCT, ask_quote, -quantity))

        if orders:
            result[self.PRODUCT] = orders

        return result, 0, ""

