"""FreqaiLgbmV1Pro — FreqaiLgbmV1 with ProRisk trade management (ATR stop, 1 % risk sizing, half off at +1R,
chandelier trail, 72 h time stop) instead of the fixed RiskProfile exits. See pro_risk.py. Market: spot."""

from FreqaiLgbmV1 import FreqaiLgbmV1
from pro_risk import ProRisk


class FreqaiLgbmV1Pro(ProRisk, FreqaiLgbmV1):
    pass
