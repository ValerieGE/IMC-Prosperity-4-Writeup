import json

from datamodel import Order, TradingState


class Trader:
    PRODUCT = "ASH_COATED_OSMIUM"
    POSITION_LIMIT = 80
    MAF_BID = 1501

    EMA_ALPHA = 0.01
    MICRO_COEF = 0.15
    IMBALANCE_COEF = 0.0
    DEPTH_IMBALANCE_COEF = 0.5
    REVERSION_COEF = -0.35
    INVENTORY_DIVISOR = 30.0

    MAKER_EDGE = 0.0
    TAKE_EDGE = 2.0
    IMPROVE_TICKS = 1
    QUOTE_SIZE = 12
    MIN_SPREAD = 5

    def bid(self):
        return self.MAF_BID

    def run(self, state: TradingState):
        result = {}
        order_depth = state.order_depths.get(self.PRODUCT)
        if order_depth is None:
            return result, 0, state.traderData or ""

        memory = self._load_memory(state.traderData)
        product_memory = memory.get(self.PRODUCT, {})

        sorted_bids = sorted(order_depth.buy_orders.items(), reverse=True)
        sorted_asks = sorted(order_depth.sell_orders.items())
        if not sorted_bids and not sorted_asks:
            return result, 0, json.dumps(memory)

        best_bid = sorted_bids[0][0] if sorted_bids else None
        best_ask = sorted_asks[0][0] if sorted_asks else None
        best_bid_volume = sorted_bids[0][1] if sorted_bids else 0
        best_ask_volume = abs(sorted_asks[0][1]) if sorted_asks else 0

        if best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) / 2
            spread = best_ask - best_bid
        elif best_bid is not None:
            mid = float(best_bid)
            spread = None
        else:
            mid = float(best_ask)
            spread = None

        previous_mid = product_memory.get("previous_mid", mid)
        previous_ema = product_memory.get("ema", mid)
        mid_diff = mid - previous_mid
        ema = self.EMA_ALPHA * mid + (1 - self.EMA_ALPHA) * previous_ema

        l1_depth = best_bid_volume + best_ask_volume
        if l1_depth > 0:
            imbalance = (best_bid_volume - best_ask_volume) / l1_depth
        else:
            imbalance = 0.0

        bid_depth = sum(max(volume, 0) for _, volume in sorted_bids)
        ask_depth = sum(abs(volume) for _, volume in sorted_asks)
        total_depth = bid_depth + ask_depth
        if total_depth > 0:
            depth_imbalance = (bid_depth - ask_depth) / total_depth
        else:
            depth_imbalance = 0.0

        if best_bid is not None and best_ask is not None and l1_depth > 0:
            microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / l1_depth
        else:
            microprice = mid

        position = state.position.get(self.PRODUCT, 0)
        fair = ema
        fair += self.MICRO_COEF * (microprice - mid)
        fair += self.IMBALANCE_COEF * imbalance
        fair += self.DEPTH_IMBALANCE_COEF * depth_imbalance
        fair += self.REVERSION_COEF * mid_diff
        fair -= position / self.INVENTORY_DIVISOR

        orders = []
        buy_capacity = self.POSITION_LIMIT - position
        sell_capacity = self.POSITION_LIMIT + position

        for ask_price, ask_volume in sorted_asks:
            if ask_price > fair - self.TAKE_EDGE or buy_capacity <= 0:
                break
            quantity = min(buy_capacity, abs(ask_volume))
            if quantity > 0:
                orders.append(Order(self.PRODUCT, ask_price, quantity))
                buy_capacity -= quantity

        for bid_price, bid_volume in sorted_bids:
            if bid_price < fair + self.TAKE_EDGE or sell_capacity <= 0:
                break
            quantity = min(sell_capacity, bid_volume)
            if quantity > 0:
                orders.append(Order(self.PRODUCT, bid_price, -quantity))
                sell_capacity -= quantity

        if (
            best_bid is not None
            and best_ask is not None
            and spread is not None
            and spread >= self.MIN_SPREAD
        ):
            bid_cap = int(fair - self.MAKER_EDGE)
            ask_cap = int(fair + self.MAKER_EDGE + 0.999999)
            bid_quote = min(best_bid + self.IMPROVE_TICKS, bid_cap)
            ask_quote = max(best_ask - self.IMPROVE_TICKS, ask_cap)

            if bid_quote < ask_quote and buy_capacity > 0:
                orders.append(Order(self.PRODUCT, bid_quote, min(self.QUOTE_SIZE, buy_capacity)))

            if bid_quote < ask_quote and sell_capacity > 0:
                orders.append(Order(self.PRODUCT, ask_quote, -min(self.QUOTE_SIZE, sell_capacity)))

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
