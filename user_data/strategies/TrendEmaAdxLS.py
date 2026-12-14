"""
TrendEmaAdxLS — TrendEmaAdx for USDT-M futures: the same long rules plus their mirror for shorts.

Short entry: fast EMA crosses below slow EMA, ADX shows a trend, price below the 4h EMA-200.
Short exit: fast EMA crosses back above slow EMA; plus the shared stop-loss / ROI / trailing
(Freqtrade applies them to shorts by profit, so -5 % stop = price +5 % against the short).
Leverage 1 by default (owner's decision 2026-12-14); backtests can test more with LEVERAGE=<x>. Futures only: run with config.futures.json.
"""

from datetime import datetime

from pandas import DataFrame
from technical import qtpylib

from TrendEmaAdx import TrendEmaAdx


class TrendEmaAdxLS(TrendEmaAdx):
    can_short = True

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_entry_trend(dataframe, metadata)
        dataframe.loc[
            qtpylib.crossed_below(dataframe["ema_fast"], dataframe["ema_slow"])
            & (dataframe["adx"] > self.adx_min.value)
            & (dataframe["close"] < dataframe["ema200_4h"])
            & (dataframe["volume"] > 0),
            ["enter_short", "enter_tag"],
        ] = (1, "ema_cross_down_adx")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_exit_trend(dataframe, metadata)
        dataframe.loc[
            qtpylib.crossed_above(dataframe["ema_fast"], dataframe["ema_slow"])
            & (dataframe["volume"] > 0),
            ["exit_short", "exit_tag"],
        ] = (1, "ema_cross_up")
        return dataframe

    def leverage(
        self, pair: str, current_time: datetime, current_rate: float, proposed_leverage: float,
        max_leverage: float, entry_tag: str | None, side: str, **kwargs,
    ) -> float:
        # Default 1 (owner rule). Backtests may raise it with LEVERAGE=<x> (config key project_leverage).
        return min(float(self.config.get("project_leverage", 1.0)), max_leverage)
