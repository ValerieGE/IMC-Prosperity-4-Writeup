import json
import math

from datamodel import Order, TradingState


class Trader:
    VELVET = "VELVETFRUIT_EXTRACT"
    VOUCHERS = (
        "VEV_4000",
        "VEV_4500",
        "VEV_5000",
        "VEV_5100",
        "VEV_5200",
        "VEV_5300",
        "VEV_5400",
        "VEV_5500",
        "VEV_6000",
        "VEV_6500",
    )
    STRIKES = {product: int(product.split("_")[1]) for product in VOUCHERS}

    VELVET_LIMIT = 200
    VOUCHER_LIMIT = 300

    VELVET_EMA_ALPHA = 0.065
    VELVET_EMA_PULL = -0.45
    VELVET_MICRO_COEF = 0.30
    VELVET_IMBALANCE_COEF = 0.50
    VELVET_DEPTH_IMBALANCE_COEF = 0.0
    VELVET_REVERSION_COEF = -0.25
    VELVET_MAKER_EDGE = 0.75
    VELVET_TAKE_EDGE = 1.5
    VELVET_IMPROVE_TICKS = 1
    VELVET_QUOTE_SIZE = 20

    OPTION_UNDER_MICRO_COEF = 0.75
    OPTION_UNDER_IMBALANCE_COEF = 1.0
    OPTION_UNDER_REVERSION_COEF = 0.1
    OPTION_TAKE_EDGE = 1.0
    OPTION_MAKER_EDGE = 0.0
    OPTION_IMPROVE_TICKS = 1
    OPTION_QUOTE_SIZE = 5

    YEAR_DAYS = 365.0
    TTE_DAYS = 5.0
    DEFAULT_SIGMA = 0.233
    IV_BY_STRIKE = {
        5000: 0.233,
        5100: 0.232,
        5200: 0.233,
        5300: 0.235,
        5400: 0.221,
        5500: 0.239,
    }

    def run(self, state: TradingState):
        result = {}
        memory = self._load_memory(state.traderData)

        velvet_depth = state.order_depths.get(self.VELVET)
        velvet_book = self._book_features(velvet_depth) if velvet_depth is not None else None
        if velvet_book is None:
            return result, 0, json.dumps(memory)

        velvet_memory = memory.get(self.VELVET, {})
        previous_mid = velvet_memory.get("previous_mid", velvet_book["mid"])
        previous_ema = velvet_memory.get("ema", velvet_book["mid"])
        last_mid_diff = velvet_book["mid"] - previous_mid
        ema = self.VELVET_EMA_ALPHA * velvet_book["mid"] + (1 - self.VELVET_EMA_ALPHA) * previous_ema

        velvet_fair = ema
        velvet_fair += self.VELVET_EMA_PULL * (ema - velvet_book["mid"])
        velvet_fair += self.VELVET_MICRO_COEF * (velvet_book["microprice"] - velvet_book["mid"])
        velvet_fair += self.VELVET_IMBALANCE_COEF * velvet_book["imbalance"]
        velvet_fair += self.VELVET_DEPTH_IMBALANCE_COEF * velvet_book["depth_imbalance"]
        velvet_fair += self.VELVET_REVERSION_COEF * last_mid_diff

        velvet_position = state.position.get(self.VELVET, 0)
        velvet_orders = self._orders_for_book(
            self.VELVET,
            velvet_book,
            velvet_fair,
            velvet_position,
            self.VELVET_LIMIT,
            self.VELVET_TAKE_EDGE,
            self.VELVET_MAKER_EDGE,
            self.VELVET_IMPROVE_TICKS,
            self.VELVET_QUOTE_SIZE,
        )
        if velvet_orders:
            result[self.VELVET] = velvet_orders

        adjusted_underlying = velvet_book["mid"]
        adjusted_underlying += self.OPTION_UNDER_MICRO_COEF * (velvet_book["microprice"] - velvet_book["mid"])
        adjusted_underlying += self.OPTION_UNDER_IMBALANCE_COEF * velvet_book["imbalance"]
        adjusted_underlying += self.OPTION_UNDER_REVERSION_COEF * last_mid_diff

        for product in self.VOUCHERS:
            order_depth = state.order_depths.get(product)
            book = self._book_features(order_depth) if order_depth is not None else None
            if book is None:
                continue
            fair = self._option_fair(product, adjusted_underlying)
            position = state.position.get(product, 0)
            orders = self._orders_for_book(
                product,
                book,
                fair,
                position,
                self.VOUCHER_LIMIT,
                self.OPTION_TAKE_EDGE,
                self.OPTION_MAKER_EDGE,
                self.OPTION_IMPROVE_TICKS,
                self.OPTION_QUOTE_SIZE,
            )
            if orders:
                result[product] = orders

        memory[self.VELVET] = {"previous_mid": velvet_book["mid"], "ema": ema}
        return result, 0, json.dumps(memory)

    def _orders_for_book(
        self,
        product: str,
        book: dict,
        fair: float,
        position: int,
        limit: int,
        take_edge: float,
        maker_edge: float,
        improve_ticks: int,
        quote_size: int,
    ):
        orders = []
        buy_capacity = limit - position
        sell_capacity = limit + position

        for ask_price, ask_volume in book["asks"]:
            if ask_price > fair - take_edge or buy_capacity <= 0:
                break
            quantity = min(buy_capacity, abs(ask_volume))
            if quantity > 0:
                orders.append(Order(product, ask_price, quantity))
                buy_capacity -= quantity

        for bid_price, bid_volume in book["bids"]:
            if bid_price < fair + take_edge or sell_capacity <= 0:
                break
            quantity = min(sell_capacity, bid_volume)
            if quantity > 0:
                orders.append(Order(product, bid_price, -quantity))
                sell_capacity -= quantity

        if book["best_bid"] is not None and book["best_ask"] is not None:
            bid_cap = math.floor(fair - maker_edge)
            ask_cap = math.ceil(fair + maker_edge)
            bid_quote = min(book["best_bid"] + improve_ticks, bid_cap)
            ask_quote = max(book["best_ask"] - improve_ticks, ask_cap)
            if bid_quote < ask_quote and buy_capacity > 0:
                orders.append(Order(product, bid_quote, min(quote_size, buy_capacity)))
            if bid_quote < ask_quote and sell_capacity > 0:
                orders.append(Order(product, ask_quote, -min(quote_size, sell_capacity)))

        return orders

    def _option_fair(self, product: str, underlying_price: float) -> float:
        strike = self.STRIKES[product]
        sigma = self.IV_BY_STRIKE.get(strike, self.DEFAULT_SIGMA)
        t = self.TTE_DAYS / self.YEAR_DAYS
        return self._bs_call_price(max(1e-9, underlying_price), strike, t, sigma)

    @staticmethod
    def _book_features(order_depth):
        bids = sorted(order_depth.buy_orders.items(), reverse=True)
        asks = sorted(order_depth.sell_orders.items())
        if not bids and not asks:
            return None

        best_bid = bids[0][0] if bids else None
        best_ask = asks[0][0] if asks else None
        best_bid_volume = bids[0][1] if bids else 0
        best_ask_volume = abs(asks[0][1]) if asks else 0

        if best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) / 2
        elif best_bid is not None:
            mid = float(best_bid)
        else:
            mid = float(best_ask)

        l1_depth = best_bid_volume + best_ask_volume
        imbalance = (best_bid_volume - best_ask_volume) / l1_depth if l1_depth > 0 else 0.0
        if best_bid is not None and best_ask is not None and l1_depth > 0:
            microprice = (best_ask * best_bid_volume + best_bid * best_ask_volume) / l1_depth
        else:
            microprice = mid

        bid_depth = sum(max(volume, 0) for _, volume in bids)
        ask_depth = sum(abs(volume) for _, volume in asks)
        total_depth = bid_depth + ask_depth
        depth_imbalance = (bid_depth - ask_depth) / total_depth if total_depth > 0 else 0.0

        return {
            "bids": bids,
            "asks": asks,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "mid": mid,
            "microprice": microprice,
            "imbalance": imbalance,
            "depth_imbalance": depth_imbalance,
        }

    @staticmethod
    def _bs_call_price(s: float, k: float, t: float, sigma: float) -> float:
        if t <= 0 or sigma <= 0:
            return max(0.0, s - k)
        vol_sqrt_t = sigma * math.sqrt(t)
        if vol_sqrt_t <= 0:
            return max(0.0, s - k)
        d1 = (math.log(s / k) + 0.5 * sigma * sigma * t) / vol_sqrt_t
        d2 = d1 - vol_sqrt_t
        return s * Trader._norm_cdf(d1) - k * Trader._norm_cdf(d2)

    @staticmethod
    def _norm_cdf(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    @staticmethod
    def _load_memory(trader_data: str):
        if not trader_data:
            return {}
        try:
            data = json.loads(trader_data)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
