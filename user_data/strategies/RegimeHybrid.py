"""
RegimeHybrid — one futures strategy that switches its method with the market regime (stage 5, 2026-12-14).

Built from the two best partial results of stage 5:
- RegimeMomentum (spot) beat the market in both periods, earning in the bull regime;
- FreqaiLgbmLSPro with no exit signal earned in the bear period with ML shorts.

Regime, momentum rank and crash guard come from regime_core.RegimeCore.
- Bull: long the top 3 of 10 coins by risk-adjusted 30-day momentum; exit when out of the top 5,
  momentum < 0, the regime turns bear or (crash guard on) BTC crashes. Stop -15 %, equal stake.
- Bear: ML shorts (FreqAI regressor predicts the 12-hour mean move; short when below -1 %),
  managed by ProRisk: ATR stop, 1 % risk sizing, half off at +1R, chandelier trail, 72 h time stop.
  No exit signal for shorts (that version did best).
- No ML longs, no momentum shorts (both lost money in stage 5).
Futures only, leverage 1 unless LEVERAGE is set. Use with VARIANT=lgbm-reg-lean-fut.
Variants: RegimeHybridCrash5/7/10 = crash guard at -5 / -7 / -10 % from BTC's 24 h high.
"""

from pandas import DataFrame

from FreqaiLgbmLS import FreqaiLgbmLS
from pro_risk import ProRisk
from regime_core import RegimeCore


class RegimeHybrid(RegimeCore, ProRisk, FreqaiLgbmLS):
    stoploss = -0.15          # floor for momentum longs; ML shorts get their tighter ATR stop
    use_exit_signal = True
    startup_candle_count = 130  # daily candles loaded live for the regime SMA100 (see regime_core)

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_indicators(dataframe, metadata)
        return self.add_regime_columns(dataframe, metadata["pair"])

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[self.mom_long_entry(df), ["enter_long", "enter_tag"]] = (1, "mom_long")
        df.loc[
            (df["bull"] == 0) & (df["do_predict"] == 1)
            & (df["&-s_close"] < -self.entry_threshold.value) & (df["volume"] > 0),
            ["enter_short", "enter_tag"],
        ] = (1, "ml_short")
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[self.mom_long_exit(df), ["exit_long", "exit_tag"]] = (1, "lost_strength")
        return df  # shorts: no exit signal, ProRisk exits only

    # --- ProRisk only for the ML shorts; momentum longs: equal stake, -15 % stop, signal exits ---
    def custom_stake_amount(self, pair, current_time, current_rate, proposed_stake, min_stake,
                            max_stake, leverage, entry_tag, side, **kwargs):
        if side == "long":
            return self.mom_long_stake(pair, proposed_stake, min_stake, max_stake)
        return super().custom_stake_amount(pair, current_time, current_rate, proposed_stake, min_stake,
                                           max_stake, leverage, entry_tag, side, **kwargs)

    def custom_stoploss(self, pair, trade, current_time, current_rate, current_profit, after_fill, **kwargs):
        if not trade.is_short:
            return None
        return super().custom_stoploss(pair, trade, current_time, current_rate, current_profit, after_fill, **kwargs)

    def adjust_trade_position(self, trade, *args, **kwargs):
        if not trade.is_short:
            return None
        return super().adjust_trade_position(trade, *args, **kwargs)

    def custom_exit(self, pair, trade, *args, **kwargs):
        if not trade.is_short:
            return None
        return super().custom_exit(pair, trade, *args, **kwargs)


class RegimeHybridCrash5(RegimeHybrid):
    crash_drop = 0.05


class RegimeHybridCrash7(RegimeHybrid):
    crash_drop = 0.07


class RegimeHybridCrash10(RegimeHybrid):
    crash_drop = 0.10


class RegimeHybridSlope(RegimeHybrid):
    regime_slope_days = 10


class RegimeHybridVol(RegimeHybrid):
    vol_sizing = True


class RegimeHybridSlopeVol(RegimeHybrid):
    regime_slope_days = 10
    vol_sizing = True


class RegimeHybridSlope5(RegimeHybrid):
    regime_slope_days = 5


class RegimeHybridSlope20(RegimeHybrid):
    regime_slope_days = 20
