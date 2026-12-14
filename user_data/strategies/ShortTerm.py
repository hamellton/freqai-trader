"""
Short-horizon strategies (2026-12-14): every trade closes the same day, so profit is booked daily.
Rules, sources and results: SHORT_TERM.md.

IntradayMom   Bitcoin intraday time-series momentum (Shen, Urquhart, Wang 2022): the sign of the first
              half hour of the UTC day (00:00-00:30) predicts the last half hour (23:30-24:00). Trade the last
              half hour in that direction. Timeframe 15m (pass --timeframe 15m).
VolBreakout   Larry Williams volatility breakout: buy when price rises above today's open + 0.5 x yesterday's
              range, only if today's open is above the 5-day average close; exit at the end of the UTC day.
              Timeframe 1h.
QuickRevert   Short-term mean reversion in the trend (Connors RSI(2) style): buy when RSI(2) < 10 while the
              close is above the 200-hour EMA; exit when the close is back above the 5-bar average, or after 3 h.
              Timeframe 15m (pass --timeframe 15m).

Every rule is written for longs; *LS classes (futures) also trade shorts on the mirrored chart (prices negated),
so long and short rules are exactly symmetric. The rules use price differences, never ratios, so mirroring holds.
*Ctl classes are the random control: the same exits and the same number of entries per pair, at random times
(and, for LS, in a random direction). A rule has an edge only if it beats its control.
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from pandas import DataFrame

from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy

from risk_profile import RiskProfile


def mirror(d: DataFrame) -> DataFrame:
    m = d[["date", "open", "high", "low", "close", "volume"]].copy()
    m["open"], m["close"] = -d["open"], -d["close"]
    m["high"], m["low"] = -d["low"], -d["high"]
    return m


def rsi(close: pd.Series, n: int) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-delta).clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _hash_u(idx: pd.Series, seed: int, a: int, b: int) -> pd.Series:
    return ((idx * a + seed * b) % 10007) / 10007.0


class _ShortBase(RiskProfile, IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "15m"
    can_short = False
    control = False
    process_only_new_candles = True
    startup_candle_count = 900          # 200 h EMA on 15m needs ~800 candles

    stoploss = -0.03
    minimal_roi = {"0": 100.0}
    trailing_stop = False
    use_exit_signal = True              # custom_exit (time exits) runs only with exit signals on
    tag = "short"

    # --- per strategy ---
    def long_setup(self, d: DataFrame) -> pd.Series:
        raise NotImplementedError

    def long_exit(self, d: DataFrame) -> pd.Series:
        return pd.Series(False, index=d.index)

    def eligible(self, d: DataFrame) -> pd.Series:
        """Candles where the random control may enter."""
        return pd.Series(True, index=d.index)

    def time_exit(self, trade: Trade, current_time: datetime) -> str | None:
        return None

    # --- plumbing ---
    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        d = dataframe
        ok = d["volume"] > 0
        sig_l = self.long_setup(d).fillna(False).astype(bool) & ok
        sig_s = (self.long_setup(mirror(d)).fillna(False).astype(bool) & ok & ~sig_l) if self.can_short \
            else pd.Series(False, index=d.index)
        if self.control:
            elig = self.eligible(d) & ok
            n_real = int(sig_l.sum() + sig_s.sum())
            rate = n_real / max(int(elig.sum()), 1)
            seed = sum(map(ord, metadata["pair"]))
            step = pd.Timedelta(self.timeframe.replace("m", "min"))
            idx = (d["date"] - pd.Timestamp(0, tz="UTC")) // step
            pick = elig & (_hash_u(idx, seed, 2654435761, 40503) < rate)
            if self.can_short:
                short = _hash_u(idx, seed, 40503, 2654435761) < 0.5
                sig_l, sig_s = pick & ~short, pick & short
            else:
                sig_l, sig_s = pick, pd.Series(False, index=d.index)
        d.loc[sig_l, ["enter_long", "enter_tag"]] = (1, self.tag + ("_ctl" if self.control else ""))
        if self.can_short:
            d.loc[sig_s, ["enter_short", "enter_tag"]] = (1, self.tag + ("_ctl" if self.control else "") + "_short")
        return d

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        d = dataframe
        d.loc[self.long_exit(d).fillna(False).astype(bool), "exit_long"] = 1
        if self.can_short:
            d.loc[self.long_exit(mirror(d)).fillna(False).astype(bool), "exit_short"] = 1
        return d

    def custom_exit(self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
                    current_profit: float, **kwargs):
        return self.time_exit(trade, current_time)


# ------------------------------------------------------------------------------------------------
# 1. Intraday momentum: first half hour of the UTC day -> last half hour.
# ------------------------------------------------------------------------------------------------
class IntradayMom(_ShortBase):
    timeframe = "15m"
    tag = "intraday_mom"
    stoploss = -0.02

    @staticmethod
    def _signal_candle(d: DataFrame) -> pd.Series:
        t = d["date"]
        return (t.dt.hour == 23) & (t.dt.minute == 15)      # closes 23:30, entry at the 23:30 open

    def long_setup(self, d: DataFrame) -> pd.Series:
        t = d["date"]
        day = t.dt.floor("D")
        o = d["open"].where((t.dt.hour == 0) & (t.dt.minute == 0))
        c = d["close"].where((t.dt.hour == 0) & (t.dt.minute == 15))
        first = (c.groupby(day).transform("max") - o.groupby(day).transform("max"))  # known from 00:30
        return self._signal_candle(d) & (first > 0)

    def eligible(self, d: DataFrame) -> pd.Series:
        return self._signal_candle(d)

    def time_exit(self, trade: Trade, current_time: datetime) -> str | None:
        return "half_hour" if current_time - trade.open_date_utc >= timedelta(minutes=25) else None


# ------------------------------------------------------------------------------------------------
# 2. Volatility breakout (Larry Williams), exit at the end of the UTC day.
# ------------------------------------------------------------------------------------------------
class VolBreakout(_ShortBase):
    timeframe = "1h"
    tag = "vol_breakout"
    startup_candle_count = 24 * 8
    k = 0.5
    ma_days = 5
    last_entry_hour = 21

    def long_setup(self, d: DataFrame) -> pd.Series:
        day = d["date"].dt.floor("D")
        g = d.groupby(day)
        daily = pd.DataFrame({"high": g["high"].max(), "low": g["low"].min(), "close": g["close"].last()})
        prev = daily.shift(1)                                    # yesterday, complete
        ma = daily["close"].shift(1).rolling(self.ma_days).mean()
        day_open = g["open"].transform("first")
        rng = day.map(prev["high"] - prev["low"])
        level = day_open + self.k * rng
        crossed = (d["close"] > level) & (day_open > day.map(ma)) & (d["date"].dt.hour <= self.last_entry_hour)
        first_today = crossed.astype(int).groupby(day).cumsum() == 1
        return crossed & first_today

    def eligible(self, d: DataFrame) -> pd.Series:
        return d["date"].dt.hour <= self.last_entry_hour

    def time_exit(self, trade: Trade, current_time: datetime) -> str | None:
        day_end = trade.open_date_utc.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return "day_close" if current_time >= day_end - timedelta(minutes=5) else None


# ------------------------------------------------------------------------------------------------
# 3. Quick mean reversion in the trend (RSI(2)).
# ------------------------------------------------------------------------------------------------
class QuickRevert(_ShortBase):
    timeframe = "15m"
    tag = "quick_revert"
    rsi_n, rsi_low = 2, 10
    trend_n = 800          # 200 h on 15m
    max_hold = timedelta(hours=3)

    def long_setup(self, d: DataFrame) -> pd.Series:
        ema = d["close"].ewm(span=self.trend_n, adjust=False).mean()
        return (rsi(d["close"], self.rsi_n) < self.rsi_low) & (d["close"] > ema)

    def long_exit(self, d: DataFrame) -> pd.Series:
        return d["close"] > d["close"].rolling(5).mean()

    def time_exit(self, trade: Trade, current_time: datetime) -> str | None:
        return "time_stop" if current_time - trade.open_date_utc >= self.max_hold else None


# --- futures (long + short) and random controls ---
class IntradayMomLS(IntradayMom):
    can_short = True


class VolBreakoutLS(VolBreakout):
    can_short = True


class QuickRevertLS(QuickRevert):
    can_short = True


class IntradayMomCtl(IntradayMom):
    control = True


class IntradayMomLSCtl(IntradayMomLS):
    control = True


class VolBreakoutCtl(VolBreakout):
    control = True


class VolBreakoutLSCtl(VolBreakoutLS):
    control = True


class QuickRevertCtl(QuickRevert):
    control = True


class QuickRevertLSCtl(QuickRevertLS):
    control = True
