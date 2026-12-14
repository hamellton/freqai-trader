"""
RegimeHybrid — one futures strategy that switches its method with the market regime (stage 5, 2026-12-14).

Built from the two best partial results of stage 5:
- RegimeMomentum (spot) beat the market in both periods, earning in the bull regime;
- FreqaiLgbmLSPro with no exit signal earned in the bear period with ML shorts.

Regime: BTC daily close above its 100-day SMA = bull, below = bear (closed daily candles only).
- Bull: long the top 3 of 10 coins by risk-adjusted 30-day momentum (daily data), with positive
  momentum and close above the coin's 50-day SMA. Exit when out of the top 5, momentum < 0
  or the regime turns bear. Stop -15 %, equal stake.
- Bear: ML shorts (FreqAI regressor predicts the 12-hour mean move; short when below -1 %),
  managed by ProRisk: ATR stop, 1 % risk sizing, half off at +1R, chandelier trail, 72 h time stop.
  No exit signal for shorts (that version did best).
- No ML longs, no momentum shorts (both lost money in stage 5).
Main timeframe 1h (the ML model needs it); daily values are merged so that a 1h row only sees
daily candles that had closed before it. Futures only, leverage 1 unless LEVERAGE is set.
Use with VARIANT=lgbm-reg-lean-fut.
"""

import numpy as np
import pandas as pd
import talib.abstract as ta
from pandas import DataFrame

from FreqaiLgbmLS import FreqaiLgbmLS
from pro_risk import ProRisk


class RegimeHybrid(ProRisk, FreqaiLgbmLS):
    stoploss = -0.15          # floor for momentum longs; ML shorts get their tighter ATR stop
    use_exit_signal = True

    mom_days = 30
    regime_sma = 100
    pair_sma = 50
    top_n = 3
    keep_n = 5

    _daily_cache: dict = {}

    def informative_pairs(self):
        return [(p, "1d") for p in self.dp.current_whitelist()]

    # --- daily cross-sectional momentum + regime, shifted to "known after the daily close" ---
    def _daily(self) -> dict:
        pairs = self.dp.current_whitelist()
        frames = {p: self.dp.get_pair_dataframe(p, "1d") for p in pairs}
        last = max((f["date"].iloc[-1] for f in frames.values() if not f.empty), default=None)
        key = (tuple(pairs), last)
        if self._daily_cache.get("key") == key:
            return self._daily_cache
        score, mom, above = {}, {}, {}
        for p, f in frames.items():
            if f.empty:
                continue
            c = f.set_index("date")["close"]
            m = c / c.shift(self.mom_days) - 1
            vol = c.pct_change().rolling(self.mom_days).std() * np.sqrt(self.mom_days)
            score[p], mom[p] = m / vol, m
            above[p] = (c > c.rolling(self.pair_sma).mean()).astype(float)
        score = pd.DataFrame(score)
        btc = next(p for p in pairs if p.startswith("BTC/"))
        b = frames[btc].set_index("date")["close"]
        sma = b.rolling(self.regime_sma).mean()
        bull = (b > sma).astype(float).where(sma.notna())
        # A daily candle dated D closes at D + 1 day: only then are its values known.
        shift = pd.Timedelta(days=1)
        self._daily_cache = {
            "key": key,
            "rank": score.rank(axis=1, ascending=False).shift(freq=shift),
            "mom": pd.DataFrame(mom).shift(freq=shift),
            "above": pd.DataFrame(above).shift(freq=shift),
            "bull": bull.shift(freq=shift),
        }
        return self._daily_cache

    @staticmethod
    def _asof(dates: pd.Series, s: pd.Series) -> np.ndarray:
        s = s.dropna().sort_index()
        ts = "datetime64[ns, UTC]"
        right = pd.DataFrame({"known_at": pd.DatetimeIndex(s.index).astype(ts), "v": s.to_numpy()})
        left = pd.DataFrame({"date": pd.to_datetime(dates, utc=True).astype(ts).to_numpy()})
        return pd.merge_asof(left, right, left_on="date", right_on="known_at")["v"].to_numpy()

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_indicators(dataframe, metadata)
        pair, d = metadata["pair"], self._daily()
        dates = dataframe["date"]
        dataframe["bull"] = self._asof(dates, d["bull"])
        for col in ("rank", "mom", "above"):
            dataframe[f"d_{col}"] = self._asof(dates, d[col][pair]) if pair in d[col] else np.nan
        return dataframe

    def populate_entry_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[
            (df["bull"] == 1) & (df["d_rank"] <= self.top_n) & (df["d_mom"] > 0)
            & (df["d_above"] == 1) & (df["volume"] > 0),
            ["enter_long", "enter_tag"],
        ] = (1, "mom_long")
        df.loc[
            (df["bull"] == 0) & (df["do_predict"] == 1)
            & (df["&-s_close"] < -self.entry_threshold.value) & (df["volume"] > 0),
            ["enter_short", "enter_tag"],
        ] = (1, "ml_short")
        return df

    def populate_exit_trend(self, df: DataFrame, metadata: dict) -> DataFrame:
        df.loc[(df["bull"] == 0) | (df["d_rank"] > self.keep_n) | (df["d_mom"] < 0),
               ["exit_long", "exit_tag"]] = (1, "lost_strength")
        return df  # shorts: no exit signal, ProRisk exits only

    # --- ProRisk only for the ML shorts; momentum longs: equal stake, -15 % stop, signal exits ---
    def custom_stake_amount(self, pair, current_time, current_rate, proposed_stake, min_stake,
                            max_stake, leverage, entry_tag, side, **kwargs):
        if side == "long":
            return proposed_stake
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
