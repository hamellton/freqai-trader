-- One row per poll of a Freqtrade bot: the basis for equity curves, reports and the risk watchdog.
CREATE TABLE bot_snapshot (
    id               BIGSERIAL PRIMARY KEY,
    bot_id           VARCHAR(32)    NOT NULL,
    taken_at         TIMESTAMPTZ    NOT NULL,
    reachable        BOOLEAN        NOT NULL,
    error            TEXT,
    state            VARCHAR(32),
    dry_run          BOOLEAN,
    strategy         VARCHAR(128),
    balance_total    NUMERIC(24, 8),
    starting_capital NUMERIC(24, 8),
    profit_all_coin  NUMERIC(24, 8),
    profit_all_pct   NUMERIC(12, 4),
    open_trades      INTEGER,
    closed_trades    INTEGER,
    winning_trades   INTEGER,
    losing_trades    INTEGER,
    winrate          NUMERIC(8, 6),
    max_drawdown     NUMERIC(8, 6)
);

CREATE INDEX bot_snapshot_bot_time_idx ON bot_snapshot (bot_id, taken_at DESC);
