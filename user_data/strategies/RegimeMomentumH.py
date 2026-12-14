"""
RegimeMomentumH — the spot momentum strategy (RegimeMomentum) on a 1h main timeframe, so the crash guard
can react within an hour instead of a day. Signals are the same daily ones (regime_core.RegimeCore).

Spot, long only: in a bull regime hold the top 3 coins by risk-adjusted 30-day momentum; in a bear
regime stay in USDT. Stop -15 %, no ROI ladder, no trailing, no RiskProfile protections.
Variants: RegimeMomentumHCrash5/7/10 = crash guard at -5 / -7 / -10 % from BTC's 24 h high.
"""

from pandas import DataFrame

from freqtrade.strategy import IStrategy
from regime_core import RegimeCore


class RegimeMomentumH(RegimeCore, IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"
    process_only_new_candles = True
    startup_candle_count = 130  # also = daily candles loaded for the regime SMA100 (see regime_core)
    can_short = False

    stoploss = -0.15
    minimal_roi = {"0": 100.0}
    trailing_stop = False
    use_exit_signal = True
    exit_profit_only = False

    def custom_stake_amount(self, pair, current_time, current_rate, proposed_stake, min_stake,
                            max_stake, leverage, entry_tag, side, **kwargs):
        return self.mom_long_stake(pair, proposed_stake, min_stake, max_stake)

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return self.add_regime_columns(dataframe, metadata["pair"])

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[self.mom_long_entry(df), ["enter_long", "enter_tag"]] = (1, "mom_long")
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[self.mom_long_exit(df), ["exit_long", "exit_tag"]] = (1, "lost_strength")
        return df


class RegimeMomentumHCrash5(RegimeMomentumH):
    crash_drop = 0.05


class RegimeMomentumHCrash7(RegimeMomentumH):
    crash_drop = 0.07


class RegimeMomentumHCrash10(RegimeMomentumH):
    crash_drop = 0.10


class RegimeMomentumHSlope(RegimeMomentumH):
    regime_slope_days = 10


class RegimeMomentumHVol(RegimeMomentumH):
    vol_sizing = True


class RegimeMomentumHSlopeVol(RegimeMomentumH):
    regime_slope_days = 10
    vol_sizing = True


class RegimeMomentumHSlope5(RegimeMomentumH):
    regime_slope_days = 5


class RegimeMomentumHSlope20(RegimeMomentumH):
    regime_slope_days = 20
