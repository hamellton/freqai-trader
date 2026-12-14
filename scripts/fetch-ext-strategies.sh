#!/usr/bin/env bash
# Fetch third-party strategies from the official freqtrade-strategies repo (GPLv3) at a pinned commit
# into user_data/strategies_ext/ (gitignored: we test their code, we do not ship it).
# Only real trading strategies are copied (no feature demos, no order-execution algos, no 1m scalpers).
# Skipped: Heracles (needs the "ta" package), FOttStrategy (broken on current numpy).
# Patches: VolatilitySystem.leverage() 2.0 -> project_leverage (default 1, owner rule).
# Usage: scripts/fetch-ext-strategies.sh   then   scripts/backtest-ext.sh
source "$(dirname "$0")/_lib.sh"
COMMIT=0e5cccc  # 2026-12-05
dst="$ROOT/user_data/strategies_ext"; tmp="$(mktemp -d)"
git clone -q https://github.com/freqtrade/freqtrade-strategies.git "$tmp/repo"
git -C "$tmp/repo" checkout -q "$COMMIT"
# Refuse code that talks to the network, runs commands or hides code.
if grep -rlE "import (requests|urllib|socket|subprocess|http)|os\.system|os\.popen|eval\(|exec\(|base64|__import__|pickle" \
     --include="*.py" "$tmp/repo/user_data/strategies"; then
  echo "Suspicious code found, not copying."; rm -rf "$tmp"; exit 1
fi
rm -rf "$dst"; mkdir -p "$dst/spot" "$dst/futures"
s="$tmp/repo/user_data/strategies"
for f in ASDTSRockwellTrading BinHV27 ClucMay72018 CofiBitStrategy CombinedBinHAndCluc EMASkipPump \
         MACDStrategy MACDStrategy_crossed MultiRSI Quickie ReinforcedQuickie Simple SmoothOperator \
         TechnicalExampleStrategy AverageStrategy ReinforcedAverageStrategy ADXMomentum AdxSmas AwesomeMacd \
         BbandRsi TDSequentialStrategy CMCWinner; do cp "$s/berlinguyinca/$f.py" "$dst/spot/"; done
for f in Diamond MultiMa PowerTower Strategy001 Strategy001_custom_exit Strategy002 Strategy003 Strategy004 \
         Strategy005 UniversalMACD multi_tf hlhb mabStra Supertrend TrendRiderStrategy \
         PatternRecognition Bandtastic SwingHighToSky; do cp "$s/$f.py" "$dst/spot/"; done
for f in FAdxSmaStrategy FSampleStrategy FSupertrendStrategy VolatilitySystem \
         FReinforcedStrategy TrendFollowingStrategy; do cp "$s/futures/$f.py" "$dst/futures/"; done
sed -i.bak 's/^        return 2\.0$/        return float(self.config.get("project_leverage", 1.0))  # patched: leverage 1 unless LEVERAGE is set (owner rule)/' "$dst/futures/VolatilitySystem.py"
rm -f "$dst"/*/*.bak; grep -q "# patched: leverage 1" "$dst/futures/VolatilitySystem.py" || { echo "leverage patch failed"; exit 1; }
echo "$COMMIT" > "$dst/COMMIT"; rm -rf "$tmp"
echo "Copied: $(ls "$dst/spot" | wc -l | tr -d ' ') spot, $(ls "$dst/futures" | wc -l | tr -d ' ') futures strategies (commit $COMMIT)."
