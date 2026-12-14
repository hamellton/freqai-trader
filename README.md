# freqai-trader

Система автоматической торговли криптовалютой: **Freqtrade + FreqAI** (торговый движок и ML) плюс собственный сервис **control** на **Java / Spring Boot**, всё хранится в **PostgreSQL** и работает в **Docker Compose**.

> ⚠️ Сейчас работает только **виртуальная торговля** (dry-run, 1000 USDT на бота, реальные цены Binance). Реальная торговля выключена и включается только по явному решению владельца (`scripts/live-enable.sh`). Прибыльный бэктест не гарантирует прибыль.

## Что внутри

| Сервис | Что делает | Адрес (только локально) |
|---|---|---|
| `bot-ml` | FreqAI-стратегия `FreqaiLgbmV1` (LightGBM), dry-run | http://127.0.0.1:8080 (FreqUI) |
| `bot-baseline` | сторонняя стратегия `NostalgiaForInfinityX8`, спот, dry-run (до 2026-12-14 — `TrendEmaAdx`) | http://127.0.0.1:8081 |
| `bot-futures` | `NostalgiaForInfinityX8` на фьючерсах, лонг и шорт, плечо ×1, dry-run | http://127.0.0.1:8083 |
| `bot-live` | реальная торговля, **выключен** (профиль `live`) | 127.0.0.1:8082 |
| `control` | Java-сервис: опрос ботов, история состояния, позже риски, отчёты, эксперименты | http://127.0.0.1:8090/api/bots |
| `postgres` | БД `ft_ml`, `ft_baseline`, `ft_futures`, `ft_live`, `control` (базы, добавленные позже, создаёт одноразовый сервис `db-init`) | 127.0.0.1:15432 |
| `autoheal` | перезапускает зависшие контейнеры | — |

Подробнее: [ARCHITECTURE.md](ARCHITECTURE.md) · план: [PLAN.md](PLAN.md) · прогресс: [PROGRESS.md](PROGRESS.md) · стратегии: [STRATEGIES.md](STRATEGIES.md) · эксперименты: [EXPERIMENTS.md](EXPERIMENTS.md).

## Быстрый старт (macOS / Linux)

Нужен только Docker (Docker Desktop или Docker Engine с Compose v2).

```bash
scripts/init-env.sh      # создаёт .env со случайными паролями (один раз)
scripts/start.sh         # собирает образы и запускает dry-run стек
scripts/status.sh        # контейнеры, здоровье, состояние ботов
```

Откройте **FreqUI**: http://127.0.0.1:8080. Логин — `trader`, пароль — `FT_API_PASSWORD` из `.env`. Чтобы видеть обоих ботов в одном окне, добавьте второго бота: *Add bot → http://127.0.0.1:8081*.

Java-сервис отдаёт историю состояния ботов: `curl -u admin:$CONTROL_PASSWORD http://127.0.0.1:8090/api/bots`.

## Скрипты

| Скрипт | Назначение |
|---|---|
| `scripts/init-env.sh [файл]` | создать `.env` (или `.env.windows`) со случайными секретами |
| `scripts/start.sh` / `stop.sh` | запустить / остановить стек (данные сохраняются) |
| `scripts/status.sh` | статус контейнеров и ботов |
| `scripts/logs.sh [сервис]` | логи, например `scripts/logs.sh bot-ml` |
| `scripts/backup.sh` | `pg_dump` всех БД плюс конфиги и модели в `backups/` (хранятся последние 14) |
| `scripts/update.sh` | бэкап, пересборка, перезапуск |
| `scripts/download-data.sh [YYYYMMDD]` | скачать или докачать историю свечей с Binance (по умолчанию с 2023-12-01) |
| `scripts/check-data.sh [YYYY-MM-DD]` | проверить полноту данных: пропуски, начало, свежесть |
| `scripts/backtest.sh <Strategy> <insample\|oos>` | честный бэктест (комиссии, 5m, защиты) с записью в `experiments/registry.jsonl` |
| `scripts/check-bias.sh <Strategy>` | проверка на подглядывание в будущее → `experiments/bias/` |
| `scripts/test.sh` | все автоматические проверки (Java-тесты, compose, загрузка стратегий) |
| `scripts/deploy-win.sh` | выложить закоммиченную версию на Windows-хост и перезапустить |
| `scripts/pull-from-win.sh` | забрать с Windows бэкап БД, модели и логи на Mac |
| `scripts/live-enable.sh` / `live-disable.sh` | включить или выключить **реальную** торговлю (интерактивно, с подтверждением) |

## Где работает

- **Mac** — главная копия проекта: разработка, тесты, бэктесты.
- **Windows-ноутбук** — круглосуточный dry-run, зеркало Mac (деплой только через `scripts/deploy-win.sh`, руками там ничего не правится). FreqUI оттуда открывается через SSH-туннель: `scripts/tunnel-win.sh`, затем http://127.0.0.1:18080 (другие боты в FreqUI — http://127.0.0.1:18081 и http://127.0.0.1:18083). Пароли — в `.env.windows`.
- **Oracle Cloud** — позже.

## Безопасность

- Все порты слушают только `127.0.0.1`.
- Секреты — только в `.env` (в Git не попадает), у каждой машины свой файл.
- Ключи биржи для live: только *Read + Spot Trade*, **без права вывода**, с белым списком IP.
