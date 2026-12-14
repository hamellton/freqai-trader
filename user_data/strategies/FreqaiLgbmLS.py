"""
FreqaiLgbmLS — FreqaiLgbmV1 for USDT-M futures: long on a predicted rise, short on a predicted fall.

The regressor already predicts the signed move (&-s_close = mean close of the next 12 candles / close - 1),
so the short side is the mirror: enter short when the prediction is below -entry_threshold,
exit the short when the prediction turns positive. Leverage 1 by default (owner's decision 2026-12-14); backtests can test more with LEVERAGE=<x>.
Futures only: run with config.futures.json and a *-fut variant (corr pairs in futures format).
"""

from datetime import datetime
from functools import reduce

from pandas import DataFrame

from FreqaiLgbmV1 import FreqaiLgbmV1


class FreqaiLgbmLS(FreqaiLgbmV1):
    can_short = True

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df = super().populate_entry_trend(df, metadata)
        conditions = [
            df["do_predict"] == 1,
            df["&-s_close"] < -self.entry_threshold.value,
            df["volume"] > 0,
        ]
        df.loc[reduce(lambda a, b: a & b, conditions), ["enter_short", "enter_tag"]] = (
            1,
            "ml_down",
        )
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df = super().populate_exit_trend(df, metadata)
        conditions = [df["do_predict"] == 1, df["&-s_close"] > -self.exit_threshold.value]
        df.loc[reduce(lambda a, b: a & b, conditions), ["exit_short", "exit_tag"]] = (
            1,
            "ml_up",
        )
        return df

    def confirm_trade_entry(
        self, pair, order_type, amount, rate, time_in_force, current_time, entry_tag, side, **kwargs
    ) -> bool:
        # Do not chase in either direction: 0.25 % from the signal candle close.
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        close = df.iloc[-1]["close"]
        return rate >= close * 0.9975 if side == "short" else rate <= close * 1.0025

    def leverage(
        self, pair: str, current_time: datetime, current_rate: float, proposed_leverage: float,
        max_leverage: float, entry_tag: str | None, side: str, **kwargs,
    ) -> float:
        # Default 1 (owner rule). Backtests may raise it with LEVERAGE=<x> (config key project_leverage).
        return min(float(self.config.get("project_leverage", 1.0)), max_leverage)
