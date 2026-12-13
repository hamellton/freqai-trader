"""
MeanRevRsiBb — classic mean-reversion baseline (no ML).

Idea: buy a short-term oversold dip and sell the bounce back to the average.
Entry: close below the lower Bollinger band (20, 2) and RSI(14) below `rsi_buy`,
       and the 4h trend not in free fall (close above the 4h EMA-200 * `trend_floor`).
Exit:  close back above the middle band or RSI above `rsi_sell`;
       plus the shared stop-loss / ROI / trailing (RiskProfile).

Mean reversion loses in strong downtrends (the dip keeps dipping); the 4h trend floor
is the guard against that. Parameters are hyperoptable.
"""

import talib.abstract as ta
from pandas import DataFrame
from technical import qtpylib

from freqtrade.strategy import DecimalParameter, IntParameter, IStrategy, informative
from risk_profile import RiskProfile


class MeanRevRsiBb(RiskProfile, IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    # The 4h EMA-200 needs 200 four-hour candles = 800 one-hour candles.
    startup_candle_count = 820

    rsi_buy = IntParameter(15, 40, default=30, space="buy")
    trend_floor = DecimalParameter(0.85, 1.0, default=0.95, decimals=2, space="buy")
    rsi_sell = IntParameter(50, 80, default=60, space="sell")

    plot_config = {
        "main_plot": {
            "bb_lower": {"color": "grey"},
            "bb_mid": {"color": "orange"},
            "bb_upper": {"color": "grey"},
        },
        "subplots": {"RSI": {"rsi": {"color": "purple"}}},
    }

    @informative("4h")
    def populate_indicators_4h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema200"] = ta.EMA(dataframe, timeperiod=200)
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        bb = qtpylib.bollinger_bands(qtpylib.typical_price(dataframe), window=20, stds=2)
        dataframe["bb_lower"] = bb["lower"]
        dataframe["bb_mid"] = bb["mid"]
        dataframe["bb_upper"] = bb["upper"]
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] < dataframe["bb_lower"])
            & (dataframe["rsi"] < self.rsi_buy.value)
            & (dataframe["close"] > dataframe["ema200_4h"] * self.trend_floor.value)
            & (dataframe["volume"] > 0),
            ["enter_long", "enter_tag"],
        ] = (1, "bb_low_rsi")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            ((dataframe["close"] > dataframe["bb_mid"]) | (dataframe["rsi"] > self.rsi_sell.value))
            & (dataframe["volume"] > 0),
            ["exit_long", "exit_tag"],
        ] = (1, "back_to_mean")
        return dataframe
