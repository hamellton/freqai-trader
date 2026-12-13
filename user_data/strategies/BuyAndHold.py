"""
BuyAndHold — benchmark, not a trading strategy.

Buys every pair of the whitelist on the first candle with an equal share of the balance
and holds to the end of the backtest (closed by the backtest's final force-exit).
No stop-loss, no ROI, no protections. Fees are paid on entry and exit like any strategy.

Run with max_open_trades = number of pairs (see user_data/config/config.backtest-bh.json),
so the balance is split evenly across all pairs.
"""

from pandas import DataFrame

from freqtrade.strategy import IStrategy


class BuyAndHold(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False
    minimal_roi = {"0": 1000.0}  # never take profit
    stoploss = -0.99             # effectively no stop
    use_exit_signal = False
    trailing_stop = False
    startup_candle_count = 0

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["volume"] > 0, ["enter_long", "enter_tag"]] = (1, "buy_and_hold")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe
