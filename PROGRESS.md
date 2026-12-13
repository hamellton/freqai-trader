# PROGRESS

Обновляется после каждого этапа. План — в `PLAN.md`.

| Этап | Статус | Дата |
|---|---|---|
| Исследование и план | ✅ согласован (стек: гибрид Java/Spring Boot + PostgreSQL) | 2026-12-13 |
| 0. Подготовка проекта | ✅ | 2026-12-13 |
| 1. Инфраструктура | ✅ на Mac · ⏳ деплой на Windows | 2026-12-13 |
| 2. Исторические данные | ⏳ | |
| 3. Классические стратегии и бенчмарки | ⏳ | |
| 4. FreqAI | ⏳ | |
| 5. Сравнение и отбор | ⏳ | |
| 6. Dry-run 24/7 и автоматизация | ⏳ | |
| 7. Анализ результатов | ⏳ | |
| 8. Live малыми суммами | 🔒 только по явному разрешению | |

## Журнал

### 2026-12-13 — исследование
- Проверено окружение: Apple Silicon, 10 CPU, 16 ГБ RAM, ~31 ГБ свободно; Docker 29.4.3 и Compose v5.1.3 установлены, демон не запущен; Git есть, репозитория нет.
- Актуальные версии: Freqtrade 2026.11, FreqUI 3.3.1; образ `2026.11_freqai` поддерживает arm64 и amd64.
- Биржа для данных и dry-run: Binance Spot (без ключей). Для live — выбор на этапе 8.
- Составлен `PLAN.md`.

### 2026-12-13 — этапы 0–1 (Mac)
- Стек утверждён владельцем: Freqtrade + FreqAI (движок) + Java 25 / Spring Boot 4.2 / Hibernate / Flyway (`control`) + PostgreSQL 18.7. SQLite не используется.
- Официальный образ Freqtrade не содержит драйвера PostgreSQL → свой образ `docker/freqtrade/Dockerfile` (+ `psycopg[binary]` 3.3.10).
- Docker Compose: postgres, bot-ml, bot-baseline, bot-live (профиль live), control, autoheal. Все порты только на 127.0.0.1.
- Стратегии: `TrendEmaAdx` (классика), `FreqaiLgbmV1` (LightGBM), общий `risk_profile.py` (стоп, ROI, trailing, 5 защит).
- Сервис `control`: опрос ботов каждую минуту → `bot_snapshot` в PostgreSQL, REST `/api/bots`, HTTP Basic.
- Скрипты: init-env, start, stop, status, logs, backup, update, test, deploy-win, pull-from-win, live-enable/disable.
- **Проверено:** 5 Java-тестов (в т. ч. Testcontainers с настоящим PostgreSQL); оба бота healthy, FreqUI открывается; FreqAI обучил 10 моделей за 21 с; Freqtrade создал таблицы в PostgreSQL; контейнер после падения поднимается сам; данные переживают `down`/`up`; `bot-live` отказывается стартовать без флага.
- **Найдено и исправлено:** неоднозначный конструктор в `SnapshotService` (поймал тест контекста); `head -n -14` не работает на macOS; Freqtrade требует JWT-секрет ≥ 32 символов.
- **Известные ограничения:** баланс в API показывается как 950 USDT (торгуемая часть 0,95 от 1000) — учесть в отчётах; у ML-модели ~360 признаков на ~1600 точек — риск переобучения, разберём на этапе 4.

## Открытые вопросы и проблемы
- 24/7-хост: Windows-ноутбук (решено); Oracle — позже.
- Telegram-токен понадобится к этапу 6.
- GitHub-репозиторий: владелец создаёт (предложено имя `freqai-trader`), затем push.
