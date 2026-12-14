"""
RegimeMomentum — trade in the direction of the market with the strongest coins (stage 5 candidate, 2026-12-14).

Why: every indicator strategy on 5m-1h lost after fees (stages 3-5, ~50 strategies); the only positive
result came from a variant whose direction matched the market. Time-series and cross-sectional momentum
on daily data is the best-documented effect in crypto, and daily signals mean few trades (low fees).

Daily candles. Cross-sectional: every pair is ranked against the others on the same day.
- Regime: BTC daily close above its 100-day SMA = "bull", below = "bear".
  (100 days rather than the classic 200: our data starts 2023-11-01, and the in-sample evaluation
  starts 2024-03-01, so a 200-day SMA would leave the first months without a regime.)
- Score: 30-day return / 30-day volatility of daily returns (risk-adjusted momentum).
- Bull: hold the top 3 by score with positive momentum and close above their own 50-day SMA;
  exit when the coin drops out of the top 5, momentum turns negative, or the regime turns bear.
- Bear: spot stays in USDT. The futures version (RegimeMomentumLS) shorts the 3 weakest coins
  with negative momentum below their 50-day SMA; exit when out of the bottom 5, momentum turns
  positive, or the regime turns bull.
- Catastrophe stop -15 %; no ROI ladder, no trailing (daily trends need room).
- Protections: none of RiskProfile's (they are counted in candles and were sized for 1h).
All values are read only from closed daily candles of the same or earlier days (no look-ahead);
the entry fills at the next day's open.
"""

from datetime import datetime

import numpy as np
import pandas as pd
import talib.abstract as ta
from pandas import DataFrame

from freqtrade.strategy import IStrategy


class RegimeMomentum(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1d"
    process_only_new_candles = True
    startup_candle_count = 110
    can_short = False

    stoploss = -0.15
    minimal_roi = {"0": 100.0}
    trailing_stop = False
    use_exit_signal = True
    exit_profit_only = False

    mom_days = 30
    regime_sma = 100
    pair_sma = 50
    top_n = 3
    keep_n = 5

    _rank_cache: dict = {}

    # --- cross-sectional ranking ---
    def _score(self, df: DataFrame) -> pd.Series:
        ret = df["close"].pct_change()
        mom = df["close"] / df["close"].shift(self.mom_days) - 1
        vol = ret.rolling(self.mom_days).std() * np.sqrt(self.mom_days)
        return (mom / vol).set_axis(df["date"])

    def _ranks(self) -> tuple[DataFrame, DataFrame, pd.Series]:
        pairs = self.dp.current_whitelist()
        frames = {p: self.dp.get_pair_dataframe(p, self.timeframe) for p in pairs}
        last = max((f["date"].iloc[-1] for f in frames.values() if not f.empty), default=None)
        key = (tuple(pairs), last)
        if self._rank_cache.get("key") != key:
            scores = pd.DataFrame({p: self._score(f) for p, f in frames.items() if not f.empty})
            btc = next(p for p in pairs if p.startswith("BTC/"))
            b = frames[btc].set_index("date")["close"]
            regime = (b > b.rolling(self.regime_sma).mean()).where(b.rolling(self.regime_sma).count() == self.regime_sma)
            self._rank_cache = {
                "key": key,
                "top": scores.rank(axis=1, ascending=False),     # 1 = strongest
                "bottom": scores.rank(axis=1, ascending=True),   # 1 = weakest
                "regime": regime,
            }
        c = self._rank_cache
        return c["top"], c["bottom"], c["regime"]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        pair = metadata["pair"]
        top, bottom, regime = self._ranks()
        d = dataframe["date"]
        dataframe["rank_top"] = d.map(top[pair]) if pair in top else np.nan
        dataframe["rank_bottom"] = d.map(bottom[pair]) if pair in bottom else np.nan
        dataframe["bull"] = d.map(regime.astype("float"))  # 1 bull, 0 bear, NaN unknown
        dataframe["mom"] = dataframe["close"] / dataframe["close"].shift(self.mom_days) - 1
        dataframe["sma"] = ta.SMA(dataframe, timeperiod=self.pair_sma)
        return dataframe

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[
            (df["bull"] == 1) & (df["rank_top"] <= self.top_n) & (df["mom"] > 0)
            & (df["close"] > df["sma"]) & (df["volume"] > 0),
            ["enter_long", "enter_tag"],
        ] = (1, "bull_top")
        if self.can_short:
            df.loc[
                (df["bull"] == 0) & (df["rank_bottom"] <= self.top_n) & (df["mom"] < 0)
                & (df["close"] < df["sma"]) & (df["volume"] > 0),
                ["enter_short", "enter_tag"],
            ] = (1, "bear_bottom")
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[(df["bull"] == 0) | (df["rank_top"] > self.keep_n) | (df["mom"] < 0),
               ["exit_long", "exit_tag"]] = (1, "lost_strength")
        if self.can_short:
            df.loc[(df["bull"] == 1) | (df["rank_bottom"] > self.keep_n) | (df["mom"] > 0),
                   ["exit_short", "exit_tag"]] = (1, "lost_weakness")
        return df


class RegimeMomentumLS(RegimeMomentum):
    """Futures version: same longs in a bull regime, shorts of the weakest coins in a bear regime."""

    can_short = True

    def leverage(
        self, pair: str, current_time: datetime, current_rate: float, proposed_leverage: float,
        max_leverage: float, entry_tag: str | None, side: str, **kwargs,
    ) -> float:
        return min(float(self.config.get("project_leverage", 1.0)), max_leverage)


class RegimeMomentumAtr(RegimeMomentum):
    """Variant: instead of the fixed -15 % stop, a chandelier stop on daily ATR:
    initial stop = entry - 3 x ATR(14d), then best price since entry - 3 x ATR (capped at -25 %)."""

    stoploss = -0.25
    use_custom_stoploss = True
    atr_mult = 3.0

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_indicators(dataframe, metadata)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
        return dataframe

    def custom_stoploss(self, pair, trade, current_time, current_rate, current_profit, after_fill, **kwargs):
        from freqtrade.strategy import stoploss_from_absolute

        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df is None or df.empty or not df["atr"].iloc[-1] > 0:
            return None
        atr = float(df["atr"].iloc[-1])
        if trade.is_short:
            stop = min(trade.open_rate, trade.min_rate) + self.atr_mult * atr
        else:
            stop = max(trade.open_rate, trade.max_rate) - self.atr_mult * atr
        return stoploss_from_absolute(stop, current_rate, is_short=trade.is_short, leverage=trade.leverage)


class RegimeMomentumFast(RegimeMomentum):
    """Variant: faster regime switch, BTC vs its 50-day SMA."""

    regime_sma = 50


class RegimeMomentumAtrFast(RegimeMomentumAtr):
    """Variant: chandelier ATR stop + 50-day regime."""

    regime_sma = 50


class RegimeMomentumWide(RegimeMomentum):
    """Variant: more diversification, hold the top 5 (exit when out of the top 7)."""

    top_n = 5
    keep_n = 7
