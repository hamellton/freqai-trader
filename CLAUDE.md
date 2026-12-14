# CLAUDE.md — context for Claude Code sessions

Automated crypto trading system. Owner speaks Russian; answer in Russian, plain words. Docs for the owner (README, PLAN, PROGRESS, STRATEGIES, EXPERIMENTS, ARCHITECTURE) are in Russian.

## Stack (decided 2026-12-13, do not change without the owner)
- **Freqtrade 2026.11 + FreqAI** = trading engine, backtesting, dry-run, live, ML (Python lives ONLY here: `user_data/strategies/*.py`). Own image `docker/freqtrade/Dockerfile` = official `freqtradeorg/freqtrade:<tag>` + `psycopg[binary]` (official image has no PostgreSQL driver).
- **control/** = our service: Java 25, Spring Boot 4.2, JPA/Hibernate, Flyway, Gradle 9 Kotlin DSL, package `com.freqaitrader.control`. Owner prefers Java over Python for everything we write ourselves.
- **PostgreSQL 18.7**, no SQLite anywhere. DBs: `ft_ml`, `ft_baseline`, `ft_futures`, `ft_live` (owned by Freqtrade, its own migrations), `control` (Flyway, `control/src/main/resources/db/migration`). Never write into the `ft_*` databases from Java.
- Docker Compose (`docker-compose.yml`), services: postgres, db-init (one-shot, creates DBs added later), bot-ml, bot-baseline (NFI X8 spot), bot-futures (NFI X8 futures x1), bot-live (profile `live`), control, autoheal.

## Hard rules
- **No real money** without the owner's explicit written permission. `bot-live` stays behind profile `live` + `LIVE_TRADING_ENABLED=true`; never set that flag, never ask for real API keys before stage 8. Keys must never have withdrawal rights.
- No paid resources without approval.
- Never present a profitable backtest as proof; record negative results in EXPERIMENTS.md.
- New strategies/models never replace running ones automatically: promotion gate in PLAN.md section 4.
- Secrets only in `.env` / `.env.windows` (gitignored). Never print them into docs or commits.
- Bump `FREQTRADE_TAG` only after backtests pass on the new version.

## Hosts
- **Mac** (this machine, arm64): source of truth, dev, backtests. Repo root `~/Desktop/PET`.
- **Windows laptop** (`ssh orbit-win`, PowerShell, Docker Desktop + WSL2): 24/7 dry-run. Mirror only: deploy with `scripts/deploy-win.sh` (ships `git archive HEAD` + `.env.windows`), fetch runtime data back with `scripts/pull-from-win.sh`. That laptop also runs the owner's other production programs (Java, `C:\orbit`): never stop them, never reboot Windows without asking.
- **Oracle Cloud** ARM VPS: later.

## Git
- Remote: `git@github-hamellton:hamellton/freqai-trader.git` (ssh alias `github-hamellton`, owner's key).
- **`dev` is the working branch** (decided 2026-12-13): commit and push stage work to `dev`. `main` only gets merges from `dev` when the owner asks.
- Windows deploys ship whatever commit is checked out (`git archive HEAD`), normally `dev`.

## Workflow per stage
Verify (scripts/test.sh + live checks) → update docs (PROGRESS.md always) → commit + push to `dev` (pre-approved for this repo) → explain in plain Russian, with results and problems → propose the next stage.
Commit style: English, imperative, one summary line, no AI/Claude mentions, no trailers.

## Useful commands
- `scripts/test.sh` — Java tests (Testcontainers), compose validation, strategy loading.
- `cd control && ./gradlew test` — Java tests only (foojay downloads JDK 25 if missing).
- `docker compose --env-file .env run --rm --no-deps --entrypoint freqtrade bot-baseline <cmd> --config /freqtrade/user_data/config/config.base.json ...` — any Freqtrade CLI command (download-data, backtesting, lookahead-analysis).
- Freqtrade REST: `/api/v1/{ping,show_config,balance,profit,count,status,trades}`, HTTP Basic with FT_API_USERNAME/FT_API_PASSWORD.

## Layout
```
docker-compose.yml, .env.example
docker/freqtrade/Dockerfile, docker/postgres/init/01-create-databases.sh
user_data/config/      config.base.json + config.bot-ml.json / config.bot-baseline.json / config.live.json
user_data/strategies/  risk_profile.py (shared stops/ROI/trailing/protections), TrendEmaAdx.py, FreqaiLgbmV1.py
control/               Spring Boot service
scripts/               start/stop/status/logs/backup/update/test/deploy-win/pull-from-win/live-*
experiments/           registry of backtest runs (stage 3+)
```
