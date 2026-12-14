"""
RegimeCore — shared logic for the regime + momentum strategies on a 1h main timeframe (stage 5, 2026-12-14).

- Regime: BTC daily close above its regime_sma-day SMA = bull (1), below = bear (0).
- Momentum rank: 10 coins ranked each day by 30-day return / 30-day volatility (1 = strongest).
- Daily values are known only after the daily candle closes (date + 1 day); 1h rows get them via merge_asof.
- Crash guard (crash_drop, optional): BTC 1h close more than crash_drop below its highest close of the
  last 24 hours = crash. Momentum longs exit at once and no new longs for crash_cooldown_h hours.
  Uses only closed 1h candles of the same or earlier hours.

A strategy lists it before IStrategy (or a FreqAI strategy), calls add_regime_columns() in
populate_indicators and uses mom_long_entry() / mom_long_exit() masks.
"""

import numpy as np
import pandas as pd
from pandas import DataFrame

_TS = "datetime64[ns, UTC]"


class RegimeCore:
    mom_days = 30
    regime_sma = 100
    pair_sma = 50
    top_n = 3
    keep_n = 5
    crash_drop: float | None = None   # e.g. 0.07 = BTC -7 % from its 24 h high
    crash_cooldown_h = 72
    regime_slope_days = 0   # >0: bull also needs BTC's SMA to be higher than regime_slope_days ago
    vol_sizing = False      # True: long stake scaled by (median coin volatility / this coin's volatility)

    _daily_cache: dict = {}
    _crash_cache: dict = {}

    # The ranking needs every coin of the universe even when Freqtrade analyses one pair alone
    # (lookahead-analysis replaces the whitelist with a single pair), so the universe is fixed here
    # and must match the configured whitelist (config.base.json / config.futures.json).
    # Daily history comes from informative pairs: Freqtrade loads startup_candle_count candles of
    # every timeframe, so a strategy using this core needs startup_candle_count >= regime_sma + ~30.
    universe_bases = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "DOT"]

    def _universe(self) -> list[str]:
        stake = self.config.get("stake_currency", "USDT")
        suffix = f":{stake}" if self.config.get("trading_mode") == "futures" else ""
        return [f"{b}/{stake}{suffix}" for b in self.universe_bases]

    def informative_pairs(self):
        return [(p, "1d") for p in self._universe()] + [(self._btc_pair(), self.timeframe)]

    def _btc_pair(self) -> str:
        return next(p for p in self._universe() if p.startswith("BTC/"))

    def _daily(self) -> dict:
        pairs = self._universe()
        frames = {p: self.dp.get_pair_dataframe(p, "1d") for p in pairs}
        last = max((f["date"].iloc[-1] for f in frames.values() if not f.empty), default=None)
        key = (tuple(pairs), last, self.mom_days, self.regime_sma, self.pair_sma, self.regime_slope_days)
        if self._daily_cache.get("key") == key:
            return self._daily_cache
        score, mom, above, vols = {}, {}, {}, {}
        for p, f in frames.items():
            if f.empty:
                continue
            c = f.set_index("date")["close"]
            m = c / c.shift(self.mom_days) - 1
            vol = c.pct_change().rolling(self.mom_days).std() * np.sqrt(self.mom_days)
            score[p], mom[p], vols[p] = m / vol, m, vol
            above[p] = (c > c.rolling(self.pair_sma).mean()).astype(float)
        score = pd.DataFrame(score)
        b = frames[self._btc_pair()].set_index("date")["close"]
        sma = b.rolling(self.regime_sma).mean()
        up = b > sma
        if self.regime_slope_days:
            up &= sma > sma.shift(self.regime_slope_days)
        bull = up.astype(float).where(sma.notna())
        vols = pd.DataFrame(vols)
        shift = pd.Timedelta(days=1)  # a daily candle dated D is known at D + 1 day
        self._daily_cache = {
            "key": key,
            "rank": score.rank(axis=1, ascending=False).shift(freq=shift),
            "mom": pd.DataFrame(mom).shift(freq=shift),
            "above": pd.DataFrame(above).shift(freq=shift),
            "volrel": vols.div(vols.median(axis=1), axis=0).shift(freq=shift),  # 1 = median coin
            "bull": bull.shift(freq=shift),
        }
        return self._daily_cache

    def _crash(self) -> dict:
        f = self.dp.get_pair_dataframe(self._btc_pair(), self.timeframe)
        key = (f["date"].iloc[-1] if not f.empty else None, len(f), self.crash_drop, self.crash_cooldown_h)
        if self._crash_cache.get("key") == key:
            return self._crash_cache
        c = f.set_index("date")["close"]
        now = (c / c.rolling(24, min_periods=1).max() - 1 < -self.crash_drop).astype(float)
        block = now.rolling(self.crash_cooldown_h, min_periods=1).max()
        self._crash_cache = {"key": key, "now": now, "block": block}
        return self._crash_cache

    @staticmethod
    def _asof(dates: pd.Series, s: pd.Series) -> np.ndarray:
        s = s.dropna().sort_index()
        right = pd.DataFrame({"known_at": pd.DatetimeIndex(s.index).astype(_TS), "v": s.to_numpy()})
        left = pd.DataFrame({"date": pd.to_datetime(dates, utc=True).astype(_TS).to_numpy()})
        return pd.merge_asof(left, right, left_on="date", right_on="known_at")["v"].to_numpy()

    def add_regime_columns(self, dataframe: DataFrame, pair: str) -> DataFrame:
        d, dates = self._daily(), dataframe["date"]
        dataframe["bull"] = self._asof(dates, d["bull"])
        for col in ("rank", "mom", "above", "volrel"):
            dataframe[f"d_{col}"] = self._asof(dates, d[col][pair]) if pair in d[col] else np.nan
        if self.crash_drop:
            cr = self._crash()
            dataframe["crash_now"] = self._asof(dates, cr["now"])
            dataframe["crash_block"] = self._asof(dates, cr["block"])
        else:
            dataframe["crash_now"] = 0.0
            dataframe["crash_block"] = 0.0
        return dataframe

    def mom_long_stake(self, pair: str, proposed_stake: float, min_stake, max_stake) -> float:
        """Equal stake, or with vol_sizing: proposed / relative volatility, clipped to 0.5x..1.5x."""
        if not self.vol_sizing:
            return proposed_stake
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        v = df["d_volrel"].iloc[-1] if df is not None and not df.empty and "d_volrel" in df else np.nan
        k = 1.0 if not v > 0 else min(max(1.0 / v, 0.5), 1.5)
        return max(min(proposed_stake * k, max_stake), min_stake or 0.0)

    def mom_long_entry(self, df: DataFrame) -> pd.Series:
        return ((df["bull"] == 1) & (df["d_rank"] <= self.top_n) & (df["d_mom"] > 0)
                & (df["d_above"] == 1) & (df["crash_block"] != 1) & (df["volume"] > 0))

    def mom_long_exit(self, df: DataFrame) -> pd.Series:
        return ((df["bull"] == 0) | (df["d_rank"] > self.keep_n) | (df["d_mom"] < 0)
                | (df["crash_now"] == 1))
