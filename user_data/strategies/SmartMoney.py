"""
Level strategies (stage 5, 2026-12-14): breakout, false breakout, liquidity sweep and a Smart Money setup
(sweep -> displacement with a fair value gap -> retrace into the gap, in the direction of the 4h structure).

Every setup is written for longs; shorts reuse the same code on a mirrored chart (prices negated), so long and
short rules are exactly symmetric. Spot classes trade longs only; *LS classes (futures) trade both sides.
Trade management (stop beyond the level, target, 1 % risk sizing, break-even at +1R, 48 h time stop) and the
building blocks without lookahead live in smc_core.py. Rules, sources and caveats: SMART_MONEY.md.
Timeframe 1h (pass --timeframe 1h), 4h for structure.
"""

import numpy as np
import pandas as pd
from pandas import DataFrame

from freqtrade.strategy import IStrategy, informative

from risk_profile import RiskProfile
from smc_core import LevelRisk, add_common, bars_since, structure_bias, swings


def mirror(d: DataFrame) -> DataFrame:
    """The same chart upside down: a short setup on d is the long setup on mirror(d)."""
    m = d.copy()
    m["open"], m["close"] = -d["open"], -d["close"]
    m["high"], m["low"] = -d["low"], -d["high"]
    m["ema200"] = -d["ema200"]
    if "bias_4h" in d:
        m["bias_4h"] = -d["bias_4h"]
    return m


def close_pos(d: DataFrame) -> pd.Series:
    rng = (d["high"] - d["low"]).replace(0, np.nan)
    return (d["close"] - d["low"]) / rng


class _LevelBase(LevelRisk, RiskProfile, IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"
    can_short = False
    process_only_new_candles = True
    startup_candle_count = 250

    buf_atr = 0.2   # stop this many ATR beyond the level / wick

    def long_setup(self, d: DataFrame):
        """Return (signal, stop, target) for longs; implemented by each strategy."""
        raise NotImplementedError

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return add_common(dataframe)

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        d = dataframe
        ok = d["volume"] > 0
        sig_l, stop_l, tgt_l = self.long_setup(d)
        sig_l = sig_l.fillna(False) & ok & stop_l.notna() & tgt_l.notna()
        d["lv_stop"], d["lv_target"] = np.nan, np.nan
        d.loc[sig_l, ["enter_long", "enter_tag"]] = (1, self.tag)
        d.loc[sig_l, "lv_stop"], d.loc[sig_l, "lv_target"] = stop_l[sig_l], tgt_l[sig_l]
        if self.can_short:
            sig_s, stop_s, tgt_s = self.long_setup(mirror(d))
            sig_s = sig_s.fillna(False) & ok & stop_s.notna() & tgt_s.notna() & ~sig_l
            d.loc[sig_s, ["enter_short", "enter_tag"]] = (1, self.tag + "_short")
            d.loc[sig_s, "lv_stop"], d.loc[sig_s, "lv_target"] = -stop_s[sig_s], -tgt_s[sig_s]
        return d

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe


class _HtfBias:
    """4h market structure (BOS/CHoCH) as column bias_4h: +1 bullish, -1 bearish."""
    htf_swing_k = 3

    @informative("4h")
    def populate_indicators_4h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["bias"] = structure_bias(dataframe, self.htf_swing_k)
        return dataframe


# ------------------------------------------------------------------------------------------------
# 1. Breakout of the 48 h range, with volume, in the direction of EMA200; stop just under the level.
# ------------------------------------------------------------------------------------------------
class LevelBreakout(_LevelBase):
    tag = "breakout"
    range_n, vol_min, rr = 48, 1.5, 2.0

    def long_setup(self, d):
        level = d["high"].rolling(self.range_n).max().shift(1)
        sig = (d["close"] > level) & (d["vol_rel"] > self.vol_min) & (d["close"] > d["ema200"]) & (close_pos(d) > 0.7)
        stop = np.minimum(d["low"], level) - self.buf_atr * d["atr"]
        target = d["close"] + self.rr * (d["close"] - stop)
        return sig, stop, target


class LevelBreakoutLS(LevelBreakout):
    can_short = True


# ------------------------------------------------------------------------------------------------
# 2. False breakout of the 48 h range: the wick goes below the range low, the candle closes back inside.
# ------------------------------------------------------------------------------------------------
class FalseBreakout(_LevelBase):
    tag = "false_breakout"
    range_n, rr = 48, 2.0

    def long_setup(self, d):
        level = d["low"].rolling(self.range_n).min().shift(1)
        sig = (d["low"] < level) & (d["close"] > level) & (close_pos(d) > 0.5)
        stop = d["low"] - self.buf_atr * d["atr"]
        target = d["close"] + self.rr * (d["close"] - stop)
        return sig, stop, target


class FalseBreakoutLS(FalseBreakout):
    can_short = True


# ------------------------------------------------------------------------------------------------
# 3. Liquidity sweep of the last confirmed swing low, close back above it; target = the opposite
#    liquidity (last confirmed swing high), taken only if it is at least rr_min x the risk away.
# ------------------------------------------------------------------------------------------------
class LiquiditySweep(_LevelBase):
    tag = "sweep"
    swing_k, rr_min = 5, 1.5

    def long_setup(self, d):
        s = swings(d, self.swing_k)
        level = s["sl"].shift(1)
        sig = (d["low"] < level) & (d["close"] > level) & (close_pos(d) > 0.5) & self.bias_ok(d)
        stop = d["low"] - self.buf_atr * d["atr"]
        target = s["sh"]
        enough = (target - d["close"]) >= self.rr_min * (d["close"] - stop)
        return sig & enough, stop, target.where(enough)

    def bias_ok(self, d):
        return pd.Series(True, index=d.index)


class LiquiditySweepLS(LiquiditySweep):
    can_short = True


class LiquiditySweepHtf(_HtfBias, LiquiditySweep):
    """Only sweeps in the direction of the 4h structure."""
    tag = "sweep_htf"

    def bias_ok(self, d):
        return d["bias_4h"] > 0


class LiquiditySweepHtfLS(LiquiditySweepHtf):
    can_short = True


# ------------------------------------------------------------------------------------------------
# 4. Smart Money setup: 4h structure bullish; on 1h a sweep of a swing low, then a displacement candle
#    leaving a bullish fair value gap; enter on the FIRST retrace into the gap (within 24 h), in the
#    discount half of the 1h range; stop under the sweep low; target the last swing high (>= rr_min R).
# ------------------------------------------------------------------------------------------------
class SmcFvg(_HtfBias, _LevelBase):
    tag = "smc_fvg"
    swing_k, sweep_window, entry_window = 5, 12, 24
    disp_atr, rr_min = 1.0, 2.0
    use_discount = True

    def long_setup(self, d):
        s = swings(d, self.swing_k)
        sweep = d["low"] < s["sl"].shift(1)
        displacement = ((d["close"] - d["open"]).shift(1) > self.disp_atr * d["atr"].shift(1))
        fvg = (d["low"] > d["high"].shift(2)) & displacement
        event = fvg & (bars_since(sweep) <= self.sweep_window)
        fvg_id = event.cumsum()
        top = d["low"].where(event).ffill()
        bottom = d["high"].shift(2).where(event).ffill()
        sweep_low = d["low"].rolling(self.sweep_window + 2).min().where(event).ffill()
        age = bars_since(event)
        touch = (age >= 1) & (d["low"] <= top) & (fvg_id > 0)
        first_touch = touch & (touch.astype(int).groupby(fvg_id).cumsum() == 1)
        sig = first_touch & (age <= self.entry_window) & (d["close"] >= bottom) & (d["bias_4h"] > 0)
        if self.use_discount:
            sig &= d["close"] <= (s["sh"] + s["sl"]) / 2
        stop = sweep_low - self.buf_atr * d["atr"]
        target = s["sh"]
        enough = (target - d["close"]) >= self.rr_min * (d["close"] - stop)
        return sig & enough, stop, target.where(enough)


class SmcFvgLS(SmcFvg):
    can_short = True


# ------------------------------------------------------------------------------------------------
# Control: random entries with the same trade management (stop 1.5 ATR, target 2R, 1 % risk).
# A level strategy is only worth something if it beats this. Deterministic (seeded by time and pair).
# ------------------------------------------------------------------------------------------------
class RandomLevel(_LevelBase):
    tag = "random"
    entry_prob, stop_atr, rr = 0.02, 1.5, 2.0

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        self._seed = sum(map(ord, metadata["pair"]))
        return super().populate_entry_trend(dataframe, metadata)

    def long_setup(self, d):
        ts = (d["date"] - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(hours=1)  # unit-safe (data is datetime64[ms])
        u = ((ts * 2654435761 + self._seed * 40503 + (1 if d["close"].iloc[-1] < 0 else 0)) % 10007) / 10007.0
        sig = u < self.entry_prob
        stop = d["close"] - self.stop_atr * d["atr"]
        target = d["close"] + self.rr * (d["close"] - stop)
        return sig, stop, target


class RandomLevelLS(RandomLevel):
    can_short = True
