# Official Freqtrade + FreqAI image, plus the PostgreSQL driver it lacks.
# The base tag is pinned; bump it only after backtests pass on the new version (see CLAUDE.md).
ARG FREQTRADE_TAG=2026.11_freqai
FROM freqtradeorg/freqtrade:${FREQTRADE_TAG}

RUN pip install --user --no-cache-dir "psycopg[binary]==3.3.10"
