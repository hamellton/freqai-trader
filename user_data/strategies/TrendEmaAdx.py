"""
TrendEmaAdx — classic trend-following baseline (no ML).

Entry: fast EMA crosses above slow EMA, ADX shows a trend, price above the 4h EMA-200
(trade only with the higher-timeframe trend), volume present.
Exit: fast EMA crosses back below slow EMA; plus the shared stop-loss / ROI / trailing.

It is the benchmark the ML strategy must beat. Parameters are hyperoptable.
"""

import talib.abstract as ta
from pandas import DataFrame
from technical import qtpylib

from freqtrade.strategy import IStrategy, IntParameter, informative
from risk_profile import RiskProfile


class TrendEmaAdx(RiskProfile, IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    # The 4h EMA-200 needs 200 four-hour candles = 800 one-hour candles.
    startup_candle_count = 820

    ema_fast = IntParameter(8, 30, default=12, space="buy")
    ema_slow = IntParameter(30, 100, default=50, space="buy")
    adx_min = IntParameter(15, 35, default=22, space="buy")

    plot_config = {
        "main_plot": {"ema_fast": {"color": "orange"}, "ema_slow": {"color": "blue"}},
        "subplots": {"ADX": {"adx": {"color": "green"}}},
    }

    @informative("4h")
    def populate_indicators_4h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema200"] = ta.EMA(dataframe, timeperiod=200)
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        for p in set(self.ema_fast.range) | set(self.ema_slow.range):
            dataframe[f"ema_{p}"] = ta.EMA(dataframe, timeperiod=p)
        dataframe["adx"] = ta.ADX(dataframe)
        dataframe["ema_fast"] = dataframe[f"ema_{self.ema_fast.value}"]
        dataframe["ema_slow"] = dataframe[f"ema_{self.ema_slow.value}"]
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            qtpylib.crossed_above(dataframe["ema_fast"], dataframe["ema_slow"])
            & (dataframe["adx"] > self.adx_min.value)
            & (dataframe["close"] > dataframe["ema200_4h"])
            & (dataframe["volume"] > 0),
            ["enter_long", "enter_tag"],
        ] = (1, "ema_cross_up_adx")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            qtpylib.crossed_below(dataframe["ema_fast"], dataframe["ema_slow"])
            & (dataframe["volume"] > 0),
            ["exit_long", "exit_tag"],
        ] = (1, "ema_cross_down")
        return dataframe
