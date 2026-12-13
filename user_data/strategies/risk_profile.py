"""
Shared risk settings for every strategy in this project.

A strategy gets them by listing RiskProfile before IStrategy:
    class MyStrategy(RiskProfile, IStrategy): ...

Values here are starting points (see PLAN.md, section 3); they are revisited
with backtests in stages 3-5. A strategy may override any of them, but the
override must be recorded in STRATEGIES.md.
"""


class RiskProfile:
    # Hard stop-loss: close the trade at -5 %.
    stoploss = -0.05

    # Take-profit ladder (minutes since entry -> minimum profit to exit).
    minimal_roi = {
        "0": 0.06,
        "720": 0.03,   # after 12 h
        "2880": 0.01,  # after 48 h
    }

    # Trailing stop: once the trade is +2 %, follow price 1.5 % below the high.
    trailing_stop = True
    trailing_stop_positive = 0.015
    trailing_stop_positive_offset = 0.02
    trailing_only_offset_is_reached = True

    # Spot only, never short.
    can_short = False

    @property
    def protections(self):
        return [
            # Pause a pair for 2 candles after any exit (no instant re-entry).
            {"method": "CooldownPeriod", "stop_duration_candles": 2},
            # 3 stop-losses in 24 h on any pair -> pause all entries for 12 h.
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 24,
                "trade_limit": 3,
                "stop_duration_candles": 12,
                "only_per_pair": False,
            },
            # Daily loss limit: drawdown > 3 % over the last 24 h -> no entries for 24 h.
            {
                "method": "MaxDrawdown",
                "lookback_period_candles": 24,
                "trade_limit": 1,
                "stop_duration_candles": 24,
                "max_allowed_drawdown": 0.03,
            },
            # Max drawdown: > 15 % over 90 days -> no entries for a week.
            # The control service additionally stops entries until a human resumes them.
            {
                "method": "MaxDrawdown",
                "lookback_period_candles": 2160,
                "trade_limit": 1,
                "stop_duration_candles": 168,
                "max_allowed_drawdown": 0.15,
            },
            # A pair that lost > 2 % over its last trades in 3 days is paused for 24 h.
            {
                "method": "LowProfitPairs",
                "lookback_period_candles": 72,
                "trade_limit": 2,
                "stop_duration_candles": 24,
                "required_profit": -0.02,
            },
        ]
