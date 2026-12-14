"""
ProRisk — trade management the way experienced discretionary traders usually do it
(stage 5 experiment, 2026-12-14). Replaces the fixed RiskProfile exits for a strategy that
lists it first:  class X(ProRisk, SomeStrategy): ...

1. Volatility stop: initial stop = 2 x ATR(14, 1h) from entry, clamped to 1.5 %..8 %.
   This distance is "R", the risk unit of the trade.
2. Risk-based size: stake = 1 % of the account / R, capped at 20 % of the account per trade.
   A wide stop means a small position, a tight stop a bigger one; a stopped trade loses ~1 % or less.
3. Partial take-profit: at +1R close half of the position and move the stop to break-even (+fees).
4. The rest rides a chandelier trailing stop: best price since entry - 3 x ATR (only after +1R).
5. Time stop: after 72 h without reaching +0.5R and without the partial exit, close the trade.
The fixed ROI ladder and the fixed trailing stop are switched off; protections stay.
The strategy's own exit signal stays on (switch it off with config "use_exit_signal": false).
Works for longs and shorts.
"""

from datetime import datetime, timedelta

import talib.abstract as ta
from pandas import DataFrame

from freqtrade.persistence import Order, Trade
from freqtrade.strategy import stoploss_from_absolute


class ProRisk:
    stoploss = -0.10                 # hard floor only; the real stop comes from custom_stoploss
    use_custom_stoploss = True
    minimal_roi = {"0": 100.0}       # no fixed take-profit ladder
    trailing_stop = False
    position_adjustment_enable = True
    max_entry_position_adjustment = 0  # never add to a position, only scale out

    pr_atr_mult = 2.0
    pr_r_min, pr_r_max = 0.015, 0.08
    pr_risk_per_trade = 0.01
    pr_max_stake_share = 0.20
    pr_partial_share = 0.5
    pr_chandelier_mult = 3.0
    pr_time_stop = timedelta(hours=72)
    pr_fee_buffer = 0.003            # break-even stop covers the round-trip fees

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_indicators(dataframe, metadata)
        dataframe["pr_atr"] = ta.ATR(dataframe, timeperiod=14)
        return dataframe

    # --- helpers ---
    def _pr_last_atr(self, pair: str) -> float | None:
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df is None or df.empty or "pr_atr" not in df:
            return None
        atr = df["pr_atr"].iloc[-1]
        return None if atr != atr else float(atr)  # NaN check

    def _pr_r_from_atr(self, atr: float | None, price: float) -> float:
        if not atr or price <= 0:
            return 0.05
        return min(max(self.pr_atr_mult * atr / price, self.pr_r_min), self.pr_r_max)

    def _pr_r(self, trade: Trade) -> float:
        return trade.get_custom_data("pr_r") or 0.05

    # --- sizing ---
    def custom_stake_amount(
        self, pair: str, current_time: datetime, current_rate: float, proposed_stake: float,
        min_stake: float | None, max_stake: float, leverage: float, entry_tag: str | None,
        side: str, **kwargs,
    ) -> float:
        r = self._pr_r_from_atr(self._pr_last_atr(pair), current_rate)
        total = self.wallets.get_total_stake_amount()
        # The stake is margin: with leverage the position (and the loss at the stop) is stake x leverage.
        lev = max(leverage or 1.0, 1.0)
        stake = min(total * self.pr_risk_per_trade / (r * lev), total * self.pr_max_stake_share, max_stake)
        return max(stake, min_stake or 0.0)

    def order_filled(self, pair: str, trade: Trade, order: Order, current_time: datetime, **kwargs) -> None:
        # Fix R once, at the first entry fill, from the last closed candle.
        if order.ft_order_side == trade.entry_side and trade.get_custom_data("pr_r") is None:
            trade.set_custom_data("pr_r", self._pr_r_from_atr(self._pr_last_atr(pair), trade.open_rate))

    # --- exits ---
    def custom_stoploss(
        self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
        current_profit: float, after_fill: bool, **kwargs,
    ) -> float | None:
        r = self._pr_r(trade)
        entry = trade.open_rate
        reached_1r = trade.nr_of_successful_exits > 0 or (
            trade.min_rate <= entry * (1 - r) if trade.is_short else trade.max_rate >= entry * (1 + r)
        )
        atr = self._pr_last_atr(pair)
        if trade.is_short:
            stop = entry * (1 + r)
            if reached_1r:
                stop = min(stop, entry * (1 - self.pr_fee_buffer))
                if atr:
                    stop = min(stop, trade.min_rate + self.pr_chandelier_mult * atr)
        else:
            stop = entry * (1 - r)
            if reached_1r:
                stop = max(stop, entry * (1 + self.pr_fee_buffer))
                if atr:
                    stop = max(stop, trade.max_rate - self.pr_chandelier_mult * atr)
        return stoploss_from_absolute(stop, current_rate, is_short=trade.is_short, leverage=trade.leverage)

    def adjust_trade_position(
        self, trade: Trade, current_time: datetime, current_rate: float, current_profit: float,
        min_stake: float | None, max_stake: float, current_entry_rate: float,
        current_exit_rate: float, current_entry_profit: float, current_exit_profit: float, **kwargs,
    ):
        if trade.nr_of_successful_exits == 0 and not trade.has_open_orders and current_profit >= self._pr_r(trade):
            return -(trade.stake_amount * self.pr_partial_share), "partial_1R"
        return None

    def custom_exit(
        self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
        current_profit: float, **kwargs,
    ):
        if (
            trade.nr_of_successful_exits == 0
            and current_time - trade.open_date_utc >= self.pr_time_stop
            and current_profit < 0.5 * self._pr_r(trade)
        ):
            return "time_stop"
        return None
