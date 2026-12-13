"""
FreqaiLgbmV1 — ML strategy (FreqAI, LightGBM regressor by default).

Model: predicts the mean relative price change over the next `label_period_candles`
candles (12 h on 1h candles). Features: momentum, volatility, trend, volume, Bollinger
position, on 1h and 4h, also for BTC and ETH as correlated pairs, plus time of day/week.
FreqAI retrains on a sliding window (train_period_days), so the model never sees
the candles it predicts, in backtests or live.

Entry: model trusts its input (do_predict == 1, i.e. not an outlier) and predicts a
move larger than `entry_threshold` (must beat ~0.2 % round-trip fees with margin).
Exit: predicted move turns negative; plus the shared stop-loss / ROI / trailing.

Based on the official FreqaiExampleStrategy (Freqtrade 2026.11), adapted to spot-only,
with raw price/volume features removed (non-stationary) and the shared RiskProfile.
"""

from functools import reduce

import talib.abstract as ta
from pandas import DataFrame
from technical import qtpylib

from freqtrade.strategy import DecimalParameter, IStrategy
from risk_profile import RiskProfile


class FreqaiLgbmV1(RiskProfile, IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    process_only_new_candles = True
    use_exit_signal = True
    startup_candle_count = 40

    entry_threshold = DecimalParameter(0.004, 0.03, default=0.01, decimals=3, space="buy")
    exit_threshold = DecimalParameter(-0.02, 0.0, default=0.0, decimals=3, space="sell")

    plot_config = {
        "main_plot": {},
        "subplots": {
            "prediction": {"&-s_close": {"color": "blue"}},
            "do_predict": {"do_predict": {"color": "brown"}},
        },
    }

    def feature_engineering_expand_all(
        self, dataframe: DataFrame, period: int, metadata: dict, **kwargs
    ) -> DataFrame:
        dataframe["%-rsi-period"] = ta.RSI(dataframe, timeperiod=period)
        dataframe["%-mfi-period"] = ta.MFI(dataframe, timeperiod=period)
        dataframe["%-adx-period"] = ta.ADX(dataframe, timeperiod=period)
        dataframe["%-roc-period"] = ta.ROC(dataframe, timeperiod=period)
        dataframe["%-natr-period"] = ta.NATR(dataframe, timeperiod=period)
        dataframe["%-close-ema-period"] = (
            dataframe["close"] / ta.EMA(dataframe, timeperiod=period) - 1
        )

        bollinger = qtpylib.bollinger_bands(
            qtpylib.typical_price(dataframe), window=period, stds=2.2
        )
        dataframe["%-bb_width-period"] = (bollinger["upper"] - bollinger["lower"]) / bollinger[
            "mid"
        ]
        dataframe["%-bb_pos-period"] = (dataframe["close"] - bollinger["lower"]) / (
            bollinger["upper"] - bollinger["lower"]
        )
        dataframe["%-relative_volume-period"] = (
            dataframe["volume"] / dataframe["volume"].rolling(period).mean()
        )
        return dataframe

    def feature_engineering_expand_basic(
        self, dataframe: DataFrame, metadata: dict, **kwargs
    ) -> DataFrame:
        dataframe["%-pct-change"] = dataframe["close"].pct_change()
        dataframe["%-hl_range"] = (dataframe["high"] - dataframe["low"]) / dataframe["close"]
        return dataframe

    def feature_engineering_standard(
        self, dataframe: DataFrame, metadata: dict, **kwargs
    ) -> DataFrame:
        dataframe["%-day_of_week"] = dataframe["date"].dt.day_of_week
        dataframe["%-hour_of_day"] = dataframe["date"].dt.hour
        return dataframe

    def set_freqai_targets(self, dataframe: DataFrame, metadata: dict, **kwargs) -> DataFrame:
        label = self.freqai_info["feature_parameters"]["label_period_candles"]
        dataframe["&-s_close"] = (
            dataframe["close"].shift(-label).rolling(label).mean() / dataframe["close"] - 1
        )
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return self.freqai.start(dataframe, metadata, self)

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        conditions = [
            df["do_predict"] == 1,
            df["&-s_close"] > self.entry_threshold.value,
            df["volume"] > 0,
        ]
        df.loc[reduce(lambda a, b: a & b, conditions), ["enter_long", "enter_tag"]] = (
            1,
            "ml_up",
        )
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        conditions = [df["do_predict"] == 1, df["&-s_close"] < self.exit_threshold.value]
        df.loc[reduce(lambda a, b: a & b, conditions), ["exit_long", "exit_tag"]] = (
            1,
            "ml_down",
        )
        return df

    def confirm_trade_entry(
        self, pair, order_type, amount, rate, time_in_force, current_time, entry_tag, side, **kwargs
    ) -> bool:
        # Do not chase: skip if the fill price is > 0.25 % above the signal candle close.
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        return rate <= df.iloc[-1]["close"] * 1.0025
