import json

from datamodel import Order, TradingState


class Trader:
    PRODUCT = "TOMATOES"
    POSITION_LIMIT = 80

    MICRO_COEF = 0.5
    IMBALANCE_COEF = 0.0
    REVERSION_COEF = -1.25
    INVENTORY_DIVISOR = 30.0

    MAKER_EDGE = 0.25
    TAKE_EDGE = 2.0
    IMPROVE_TICKS = 1
    QUOTE_SIZE = 8
    EMA_ALPHA = 0.05

    def run(self, state: TradingState):
        result = {}
        orders = []

        order_depth = state.order_depths.get(self.PRODUCT)
        if order_depth is None:
            return result, 0, state.traderData or ""

        memory = self._load_memory(state.traderData)
        product_memory = memory.get(self.PRODUCT, {})

        sorted_bids = sorted(order_depth.buy_orders.items(), reverse=True)
        sorted_asks = sorted(order_depth.sell_orders.items())
        if not sorted_bids or not sorted_asks:
            return result, 0, json.dumps(memory)

        best_bid, best_bid_volume = sorted_bids[0]
        best_ask, best_ask_volume = sorted_asks[0]
        bid_volume = max(best_bid_volume, 0)
        ask_volume = abs(min(best_ask_volume, 0))

        mid = (best_bid + best_ask) / 2
        previous_mid = product_memory.get("previous_mid", mid)
        previous_ema = product_memory.get("ema", mid)
        mid_diff = mid - previous_mid
        ema = self.EMA_ALPHA * mid + (1 - self.EMA_ALPHA) * previous_ema

        if bid_volume + ask_volume > 0:
            microprice = (best_ask * bid_volume + best_bid * ask_volume) / (
                bid_volume + ask_volume
            )
            imbalance = (bid_volume - ask_volume) / (bid_volume + ask_volume)
        else:
            microprice = mid
            imbalance = 0.0

        position = state.position.get(self.PRODUCT, 0)
        fair = mid
        fair += self.MICRO_COEF * (microprice - mid)
        fair += self.IMBALANCE_COEF * imbalance
        fair += self.REVERSION_COEF * mid_diff
        fair -= position / self.INVENTORY_DIVISOR

        buy_capacity = self.POSITION_LIMIT - position
        sell_capacity = self.POSITION_LIMIT + position

        for ask_price, ask_volume in sorted_asks:
            if ask_price > fair - self.TAKE_EDGE or buy_capacity <= 0:
                break
            quantity = min(buy_capacity, abs(ask_volume))
            orders.append(Order(self.PRODUCT, ask_price, quantity))
            buy_capacity -= quantity

        for bid_price, bid_volume in sorted_bids:
            if bid_price < fair + self.TAKE_EDGE or sell_capacity <= 0:
                break
            quantity = min(sell_capacity, bid_volume)
            orders.append(Order(self.PRODUCT, bid_price, -quantity))
            sell_capacity -= quantity

        bid_cap = int(fair - self.MAKER_EDGE)
        ask_cap = int(fair + self.MAKER_EDGE + 0.999999)
        bid_quote = min(best_bid + self.IMPROVE_TICKS, bid_cap)
        ask_quote = max(best_ask - self.IMPROVE_TICKS, ask_cap)

        if bid_quote < ask_quote and buy_capacity > 0:
            quantity = min(self.QUOTE_SIZE, buy_capacity)
            orders.append(Order(self.PRODUCT, bid_quote, quantity))

        if bid_quote < ask_quote and sell_capacity > 0:
            quantity = min(self.QUOTE_SIZE, sell_capacity)
            orders.append(Order(self.PRODUCT, ask_quote, -quantity))

        if orders:
            result[self.PRODUCT] = orders

        memory[self.PRODUCT] = {"previous_mid": mid, "ema": ema}
        return result, 0, json.dumps(memory)

    @staticmethod
    def _load_memory(trader_data: str):
        if not trader_data:
            return {}
        try:
            data = json.loads(trader_data)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
