"""
FreqaiLgbmClsV1 — ML strategy, classification variant of FreqaiLgbmV1 (same features).

Target: "up" if the mean price over the next `label_period_candles` candles is more than
`up_move` above the current close (must beat fees with margin), otherwise "down".
The classifier returns the probability of each class as columns "up" and "down".

Entry: do_predict == 1 and P(up) > `p_enter`.
Exit:  P(up) < `p_exit`; plus the shared stop-loss / ROI / trailing.
Run with a classifier model, e.g. --freqaimodel LightGBMClassifier
(user_data/config/backtest-ml/lgbm-cls-v1.json).
"""

from functools import reduce

import numpy as np
from pandas import DataFrame, Series

from freqtrade.strategy import DecimalParameter
from FreqaiLgbmV1 import FreqaiLgbmV1


class FreqaiLgbmClsV1(FreqaiLgbmV1):
    up_move = 0.01
    p_enter = DecimalParameter(0.5, 0.8, default=0.6, decimals=2, space="buy")
    p_exit = DecimalParameter(0.2, 0.5, default=0.4, decimals=2, space="sell")

    plot_config = {
        "main_plot": {},
        "subplots": {
            "P(up)": {"up": {"color": "green"}},
            "do_predict": {"do_predict": {"color": "brown"}},
        },
    }

    def set_freqai_targets(self, dataframe: DataFrame, metadata: dict, **kwargs) -> DataFrame:
        label = self.freqai_info["feature_parameters"]["label_period_candles"]
        future_mean = dataframe["close"].shift(-label).rolling(label).mean()
        label_col = np.where(future_mean > dataframe["close"] * (1 + self.up_move), "up", "down")
        # The last `label` candles have no known future: leave them NaN so FreqAI drops them
        # (np.where alone would silently label them "down").
        dataframe["&s-up_or_down"] = Series(label_col, index=dataframe.index).where(
            future_mean.notna()
        )
        return dataframe

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        conditions = [df["do_predict"] == 1, df["up"] > self.p_enter.value, df["volume"] > 0]
        df.loc[reduce(lambda a, b: a & b, conditions), ["enter_long", "enter_tag"]] = (1, "ml_p_up")
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        conditions = [df["do_predict"] == 1, df["up"] < self.p_exit.value]
        df.loc[reduce(lambda a, b: a & b, conditions), ["exit_long", "exit_tag"]] = (1, "ml_p_down")
        return df
