# Архитектура

## Компоненты

```
                     Binance Spot — публичные данные (REST + WebSocket через ccxt)
                                          │
          ┌───────────────────────────────┼───────────────────────────────┐
          ▼                               ▼                               ▼
   bot-ml (Freqtrade+FreqAI)      bot-baseline (Freqtrade)        bot-live (Freqtrade)
   FreqaiLgbmV1, dry-run          NostalgiaForInfinityX8, спот    профиль "live", ВЫКЛЮЧЕН
   1000 USDT виртуально           1000 USDT виртуально            реальные ключи без вывода
   :8080 (API + FreqUI)           :8081                           :8082
          │ SQLAlchemy                    │                               │
          ▼                               ▼                               ▼
     ┌──────────────────────────── PostgreSQL 18 ─────────────────────────────┐
     │  ft_ml          ft_baseline          ft_live          control           │
     │  (схема Freqtrade, только он пишет)                   (Flyway, Java)    │
     └─────────────────────────────────────────────────────────────▲──────────┘
                                                                   │ JPA
   control (Java 25 / Spring Boot 4.2) :8090 ──── REST /api/v1 ────┘ (опрос ботов каждую минуту)
     ├─ снимки состояния ботов (bot_snapshot) → графики, отчёты
     ├─ [этап 6] сторож рисков: дневной убыток, макс. просадка → /stopentry + тревога
     ├─ [этап 6] ежедневный отчёт и алерты в Telegram, страница статуса моделей
     └─ [этап 5] реестр экспериментов и ворота продвижения моделей

   autoheal — перезапускает контейнеры с меткой autoheal=true, если healthcheck «unhealthy»
```

## Потоки данных
1. **Рыночные данные:** боты сами получают свечи и стакан с Binance (без ключей). FreqAI при старте докачивает историю для обучения в `user_data/data/`.
2. **Обучение:** FreqAI обучает по модели на каждую пару на окне `train_period_days`, переобучает каждые `live_retrain_hours`. Модели лежат в `user_data/models/<identifier>/`, хранятся последние `purge_old_models`.
3. **Сделки:** Freqtrade пишет сделки, ордера и блокировки в свою БД (`ft_*`).
4. **Мониторинг:** `control` раз в минуту читает `/show_config`, `/balance`, `/profit`, `/count` у каждого бота и пишет снимок в `control.bot_snapshot`. Недоступность бота тоже записывается (`reachable=false`).

## Конфигурация
- Третий виртуальный бот `bot-futures` (:8083, БД `ft_futures`): NostalgiaForInfinityX8 на фьючерсах Binance, изолированная маржа, плечо ×1. Слои: `config.base.json` → `config.futures.json` → `config.bot-futures.json` → `config.nfi.json`. Базу создаёт одноразовый сервис `db-init` (`docker/postgres/ensure-databases.sh`).
- Слои: `config.base.json` (биржа, пары, ордера, API) → `config.bot-ml.json` / `config.bot-baseline.json` / `config.live.json`.
- Риск-параметры стратегий — в `user_data/strategies/risk_profile.py` (общий для всех стратегий).
- Секреты — переменные окружения из `.env`: `FREQTRADE__API_SERVER__PASSWORD`, `FREQTRADE__DB_URL` и т. д. переопределяют значения из конфигов.

## Надёжность
| Сбой | Что происходит |
|---|---|
| Процесс упал | `restart: unless-stopped` поднимает контейнер (проверено) |
| Процесс завис | healthcheck → `unhealthy` → `autoheal` перезапускает |
| Перезапуск Docker / хоста | контейнеры стартуют сами; данные в томе `pgdata` и `user_data/` |
| Ошибки API биржи | встроенные повторы Freqtrade (ccxt), бот продолжает цикл |
| Машина целиком недоступна | [этап 6] внешний heartbeat плюс алерт |
| Потеря данных | `scripts/backup.sh` (pg_dump + конфиги + модели), копия на Mac через `pull-from-win.sh` |

## Хосты
| Хост | Роль | Особенности |
|---|---|---|
| Mac (arm64) | главная копия, разработка, бэктесты | ноутбук засыпает — не для 24/7 |
| Windows-ноутбук (amd64, Docker Desktop/WSL2) | 24/7 dry-run | зеркало; на нём же работают другие программы владельца → лимиты памяти |
| Oracle Cloud ARM | позже | — |

Один и тот же `docker-compose.yml` на всех хостах; образы мультиархитектурные (arm64/amd64).
