"""MeanRevRsiBbPro — MeanRevRsiBb with ProRisk trade management (ATR stop, 1 % risk sizing, half off at +1R,
chandelier trail, 72 h time stop) instead of the fixed RiskProfile exits. See pro_risk.py. Market: spot."""

from MeanRevRsiBb import MeanRevRsiBb
from pro_risk import ProRisk


class MeanRevRsiBbPro(ProRisk, MeanRevRsiBb):
    pass
