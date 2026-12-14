"""
Smart Money / price-action building blocks (stage 5, 2026-12-14), written so a backtest cannot see the future.

Every value in row t uses candles up to and including t only:
- a swing high/low with k candles on each side is CONFIRMED k candles later, so it becomes usable in row
  t only when t - k is the extreme of rows t-2k..t (the usual pivot code looks k candles ahead: a lookahead bug);
- a fair value gap (FVG) is known when its third candle closes;
- a sweep compares the candle with the level known BEFORE it (shift(1)).

LevelRisk is the trade management for level-based setups: the stop sits beyond the level / the sweep wick,
the target is a multiple of that risk or the opposite liquidity, the position size risks a fixed share of
the account. Strategies only have to fill two columns on signal candles: lv_stop and lv_target.
Rules and sources: SMART_MONEY.md.
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import talib.abstract as ta
from pandas import DataFrame

from freqtrade.exchange import timeframe_to_minutes
from freqtrade.persistence import Order, Trade
from freqtrade.strategy import stoploss_from_absolute


# ----------------------------------------------------------------------------------------------
# Building blocks (pure functions on an OHLCV dataframe)
# ----------------------------------------------------------------------------------------------
def bars_since(event: pd.Series) -> pd.Series:
    """Candles since the last True (0 on the event candle, NaN before the first event)."""
    idx = pd.Series(np.arange(len(event), dtype=float), index=event.index)
    return idx - idx.where(event.fillna(False).astype(bool)).ffill()


def swings(df: DataFrame, k: int) -> DataFrame:
    """Last CONFIRMED swing high / low levels (known k candles after the extreme)."""
    win = 2 * k + 1
    cand_h, cand_l = df["high"].shift(k), df["low"].shift(k)
    is_sh = cand_h.eq(df["high"].rolling(win).max())
    is_sl = cand_l.eq(df["low"].rolling(win).min())
    return pd.DataFrame({
        "sh": cand_h.where(is_sh).ffill(),
        "sl": cand_l.where(is_sl).ffill(),
        "sh_new": is_sh, "sl_new": is_sl,
    }, index=df.index)


def structure_bias(df: DataFrame, k: int) -> pd.Series:
    """Market structure: +1 after a close above the last swing high (bullish BOS / CHoCH),
    -1 after a close below the last swing low; holds until the opposite break."""
    s = swings(df, k)
    up = df["close"] > s["sh"].shift(1)
    dn = df["close"] < s["sl"].shift(1)
    bias = pd.Series(np.where(up, 1.0, np.where(dn, -1.0, np.nan)), index=df.index)
    return bias.ffill().fillna(0.0)


def add_common(df: DataFrame) -> DataFrame:
    df["atr"] = ta.ATR(df, timeperiod=14)
    df["ema200"] = ta.EMA(df, timeperiod=200)
    df["vol_rel"] = df["volume"] / df["volume"].rolling(20).mean().shift(1)
    rng = (df["high"] - df["low"]).replace(0, np.nan)
    df["close_pos"] = (df["close"] - df["low"]) / rng          # 0 = closed at the low, 1 = at the high
    df["body"] = (df["close"] - df["open"]).abs()
    return df


# ----------------------------------------------------------------------------------------------
# Trade management from levels
# ----------------------------------------------------------------------------------------------
class LevelRisk:
    """Stop beyond the level, target from the setup, size from risk. Longs and shorts."""

    stoploss = -0.12                 # hard floor only; the real stop is lv_stop via custom_stoploss
    use_custom_stoploss = True
    minimal_roi = {"0": 100.0}
    trailing_stop = False
    # Must stay True: Freqtrade calls custom_exit (target, time stop) only when exit signals are on.
    # The strategies set no exit signal columns, so exits are: stop, break-even, target, time.
    use_exit_signal = True

    lv_risk_per_trade = 0.01         # lose about 1 % of the account at the stop
    lv_max_stake_share = 0.25
    lv_r_min, lv_r_max = 0.008, 0.08 # stop distance 0.8 %..8 % (round-trip fees are 0.3 %)
    lv_breakeven_r = 1.0             # after +1R move the stop to entry + fees
    lv_fee_buffer = 0.003

    # Exit plan (config key "lv_exit_mode", set by RISK=so-* overlays; see SMART_MONEY.md "Фиксация частями"):
    #   fixed  - whole position at the setup target, break-even after +1R (the default, as before)
    #   half1r - sell 1/2 at +1R, stop to break-even, the rest at the setup target
    #   thirds - sell 1/3 at +1R and 1/3 at +2R; the last third trails 1R behind the best price, no target
    #   runner - sell 1/2 at +1R; the rest trails 1R behind the best price, no target, holds up to 7 days
    position_adjustment_enable = True    # needed for partial exits; we never add to a position
    max_entry_position_adjustment = 0
    lv_plans = {
        "fixed":  {"parts": [],                     "target": True,  "trail_r": None, "hold_h": 48},
        "half1r": {"parts": [(1.0, 0.5)],           "target": True,  "trail_r": None, "hold_h": 48},
        "thirds": {"parts": [(1.0, 1/3), (2.0, 0.5)], "target": False, "trail_r": 1.0, "hold_h": 168},
        "runner": {"parts": [(1.0, 0.5)],           "target": False, "trail_r": 1.0, "hold_h": 168},
    }

    def _lv_plan(self) -> dict:
        return self.lv_plans[self.config.get("lv_exit_mode", "fixed")]

    # --- helpers ---
    def _lv_signal_row(self, pair: str, before: datetime):
        """The signal candle: the last CLOSED candle before `before` (same rule live and in backtest)."""
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df is None or df.empty or "lv_stop" not in df:
            return None
        cut = before - timedelta(minutes=timeframe_to_minutes(self.timeframe))
        rows = df[df["date"] <= cut]
        return None if rows.empty else rows.iloc[-1]

    def _lv_levels(self, pair: str, before: datetime):
        row = self._lv_signal_row(pair, before)
        if row is None:
            return None
        stop, target = row.get("lv_stop"), row.get("lv_target")
        if stop is None or target is None or stop != stop or target != target:
            return None
        return float(stop), float(target)

    @staticmethod
    def _lv_r(price: float, stop: float) -> float:
        return abs(price - stop) / price if price > 0 else 0.0

    def leverage(self, pair: str, current_time: datetime, current_rate: float, proposed_leverage: float,
                 max_leverage: float, entry_tag: str | None, side: str, **kwargs) -> float:
        return min(float(self.config.get("project_leverage", 1.0)), max_leverage)

    # --- entry ---
    def confirm_trade_entry(self, pair: str, order_type: str, amount: float, rate: float,
                            time_in_force: str, current_time: datetime, entry_tag: str | None,
                            side: str, **kwargs) -> bool:
        lv = self._lv_levels(pair, current_time)
        if lv is None:
            return False
        stop, target = lv
        if side == "long" and not (stop < rate < target):
            return False
        if side == "short" and not (target < rate < stop):
            return False
        return self.lv_r_min <= self._lv_r(rate, stop) <= self.lv_r_max

    def custom_stake_amount(self, pair: str, current_time: datetime, current_rate: float,
                            proposed_stake: float, min_stake: float | None, max_stake: float,
                            leverage: float, entry_tag: str | None, side: str, **kwargs) -> float:
        lv = self._lv_levels(pair, current_time)
        if lv is None:
            return 0.0
        r = max(self._lv_r(current_rate, lv[0]), self.lv_r_min)
        total = self.wallets.get_total_stake_amount()
        lev = max(leverage or 1.0, 1.0)
        stake = min(total * self.lv_risk_per_trade / (r * lev), total * self.lv_max_stake_share, max_stake)
        return max(stake, min_stake or 0.0)

    def order_filled(self, pair: str, trade: Trade, order: Order, current_time: datetime, **kwargs) -> None:
        if order.ft_order_side == trade.entry_side and trade.get_custom_data("lv_stop") is None:
            lv = self._lv_levels(pair, trade.open_date_utc)
            if lv is not None:
                trade.set_custom_data("lv_stop", lv[0])
                trade.set_custom_data("lv_target", lv[1])
                trade.set_custom_data("lv_entry", float(order.safe_price))

    # --- partial exits ---
    def adjust_trade_position(self, trade: Trade, current_time: datetime, current_rate: float,
                              current_profit: float, min_stake: float | None, max_stake: float,
                              current_entry_rate: float, current_exit_rate: float,
                              current_entry_profit: float, current_exit_profit: float, **kwargs):
        parts = self._lv_plan()["parts"]
        done = trade.nr_of_successful_exits
        if done >= len(parts) or trade.has_open_orders:
            return None
        stop, entry = trade.get_custom_data("lv_stop"), trade.get_custom_data("lv_entry")
        if stop is None or entry is None:
            return None
        r = abs(entry - stop)
        at_r, share = parts[done]
        moved = (entry - current_exit_rate) if trade.is_short else (current_exit_rate - entry)
        if moved < at_r * r:
            return None
        amount = -trade.stake_amount * share      # share of what is still open
        if min_stake and abs(amount) < min_stake:
            return None
        return amount, f"tp{done + 1}_{at_r:g}R"

    # --- exits ---
    def custom_stoploss(self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
                        current_profit: float, after_fill: bool, **kwargs) -> float | None:
        stop = trade.get_custom_data("lv_stop")
        if stop is None:
            return None
        entry = trade.get_custom_data("lv_entry") or trade.open_rate
        r = abs(entry - stop)
        trail = self._lv_plan()["trail_r"]
        if trade.is_short:
            best = trade.min_rate or entry
            if best <= entry - self.lv_breakeven_r * r:
                stop = min(stop, entry * (1 - self.lv_fee_buffer))
                if trail:
                    stop = min(stop, best + trail * r)
        else:
            best = trade.max_rate or entry
            if best >= entry + self.lv_breakeven_r * r:
                stop = max(stop, entry * (1 + self.lv_fee_buffer))
                if trail:
                    stop = max(stop, best - trail * r)
        return stoploss_from_absolute(stop, current_rate, is_short=trade.is_short, leverage=trade.leverage)

    def custom_exit(self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
                    current_profit: float, **kwargs):
        plan = self._lv_plan()
        target = trade.get_custom_data("lv_target") if plan["target"] else None
        if target is not None:
            if (trade.is_short and current_rate <= target) or (not trade.is_short and current_rate >= target):
                return "target"
        if current_time - trade.open_date_utc >= timedelta(hours=plan["hold_h"]):
            return "time_stop"
        return None
