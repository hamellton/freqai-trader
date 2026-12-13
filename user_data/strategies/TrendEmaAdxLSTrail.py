"""
TrendEmaAdxLSTrail — TrendEmaAdxLS without the EMA-cross exit (stage 5c experiment).

Why: in every TrendEmaAdx backtest the EMA-cross exits lose money (they fire late, after the
move has reversed), while trailing-stop and ROI exits make money. Here trades close only by
the shared stop-loss / ROI ladder / trailing stop. Leverage 1, futures only.
"""

from TrendEmaAdxLS import TrendEmaAdxLS


class TrendEmaAdxLSTrail(TrendEmaAdxLS):
    use_exit_signal = False
