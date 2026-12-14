"""FreqaiLgbmLSPro — FreqaiLgbmLS with ProRisk trade management (ATR stop, 1 % risk sizing, half off at +1R,
chandelier trail, 72 h time stop) instead of the fixed RiskProfile exits. See pro_risk.py. Market: futures."""

from FreqaiLgbmLS import FreqaiLgbmLS
from pro_risk import ProRisk


class FreqaiLgbmLSPro(ProRisk, FreqaiLgbmLS):
    pass
