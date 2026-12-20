# Развёртывание YupiBoard на Dokploy (GHCR + GitHub Actions)

Стек деплоится в **Dokploy** как один **Docker Compose**-сервис ([`compose.dokploy.yml`](../compose.dokploy.yml)) на готовых образах из **GitHub Container Registry (GHCR)** — сервер не тратит CPU/RAM на сборку Python и Vite.

### Как устроен пайплайн

```text
git push origin main
  └─► GitHub Actions (.github/workflows/deploy.yml)
        ├─ Определяет изменённые части (backend / frontend / compose.dokploy.yml)
        ├─ Собирает и пушит нужные образы (linux/amd64) в GHCR:
        │    • ghcr.io/megaredb/yupiboard-backend:latest (+ :sha-<commit>)
        │    • ghcr.io/megaredb/yupiboard-frontend:latest (+ :sha-<commit>)
        └─ Дёргает DOKPLOY_WEBHOOK_URL
              └─► Dokploy Compose (compose.dokploy.yml)
                    ├─ pull_policy: always → скачивает свежие образы
                    ├─ migrate → применяет миграции Alembic
                    └─ перезапускает backend, worker, scheduler, frontend
```

Весь внешний трафик идёт через встроенный **Traefik** в Dokploy (`dokploy-network`) на контейнер `frontend:80`, который раздаёт SPA и проксирует `/api/`, `/media/`, `/share/` и (опционально) `/mailpit/`. Конфиг фронтенда (`DOMAIN`, `GOOGLE_CLIENT_ID`, `ANDROID_CERT_SHA256`) подставляется **в runtime** при старте контейнера `frontend`, поэтому в GitHub не нужно дублировать переменные окружения.

---

## 1. Первый пуш и проверка образов в GHCR

1. Запушьте изменения в ветку `main`.
2. Откройте вкладку **Actions** в GitHub (`Build & Deploy (Dokploy)`) и дождитесь успешной сборки обоих образов (`backend-image` и `frontend-image`).
   *(На первом запуске шаг `deploy` пропустится с сообщением `DOKPLOY_WEBHOOK_URL is not set` — это нормально.)*
3. Перейдите в GitHub → профиль/репозиторий → **Packages** и убедитесь, что оба пакета публичные (**Public**), чтобы Dokploy мог скачивать их без токена:
   - `yupiboard-backend`
   - `yupiboard-frontend`
   *(Если пакет создался как Private: Package settings → Danger Zone → Change visibility → Public.)*

---

## 2. Создание Compose-сервиса в Dokploy

1. В панели Dokploy откройте нужный **Project** (или создайте новый).
2. Нажмите **Create Service → Compose**.
3. Во вкладке **General → Provider** выберите **GitHub**:
   - **Repository:** `megaredb/YupiBoard`
   - **Branch:** `main`
   - **Compose Path:** `./compose.dokploy.yml`
4. Сохраните настройки провайдера.

---

## 3. Настройка Environment в Dokploy

Откройте вкладку **Environment** сервиса и вставьте переменные по шаблону [`.env.dokploy.example`](../.env.dokploy.example).

Обязательно заполните:
- `DOMAIN` — ваш домен без `https://` (например `yupiboard.example.com`).
- `POSTGRES_PASSWORD` — надёжный пароль БД.
- `SECRET_KEY` — сгенерируйте командой `openssl rand -hex 32`.
- `CORS_ORIGINS=["https://<ваш-домен>"]`
- `FRONTEND_URL=https://<ваш-домен>`
- `MEDIA_BASE_URL=https://<ваш-домен>/media`
- Почта:
  - для QA/staging оставьте `COMPOSE_PROFILES=mailpit` и задайте `MAILPIT_UI_AUTH=qa:<пароль>` (входящие письма будут доступны на `https://<ваш-домен>/mailpit/`);
  - для продакшена закомментируйте блок Mailpit, оставьте `COMPOSE_PROFILES=` пустым и пропишите реальный SMTP (`MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_STARTTLS=true`).
- Интеграции (если используются):
  - `GOOGLE_CLIENT_ID` и `GOOGLE_CLIENT_SECRET` (+ добавьте `https://<ваш-домен>` в *Authorized JavaScript origins* в Google Cloud Console);
  - `STRIPE_SECRET_KEY` и `STRIPE_WEBHOOK_SECRET` (+ вебхук `https://<ваш-домен>/api/v1/promotions/webhook`);
  - `ANDROID_CERT_SHA256` — отпечатки подписи APK через запятую (автоматически сгенерирует `/.well-known/assetlinks.json`);
  - `FIREBASE_CREDENTIALS_JSON` — закодируйте JSON сервисного аккаунта в одну строку base64:
    ```bash
    base64 -w 0 secrets/firebase-adminsdk.json
    ```
    и вставьте результат в `FIREBASE_CREDENTIALS_JSON` (поддерживается и сырой JSON, и base64).

Нажмите **Save**.

---

## 4. Настройка домена и HTTPS (Traefik)

1. В DNS вашего домена создайте `A`-запись, указывающую на IP VPS с Dokploy.
2. В Dokploy откройте вкладку **Domains → Add Domain**:
   - **Service Name:** `frontend`
   - **Host:** ваш домен (совпадает с `DOMAIN`)
   - **Path:** `/`
   - **Container Port:** `80`
   - **HTTPS:** включено
   - **Certificate:** `Let's Encrypt`
3. Сохраните. Внешние порты на хосте открывать не нужно — Traefik маршрутизирует запросы напрямую в `frontend:80` через `dokploy-network`.

---

## 5. Связка GitHub Actions → Dokploy Webhook

> **Важно:** выключите встроенный **Auto Deploy** в Dokploy (вкладка **General** или **Deployments**), иначе Dokploy начнёт деплой сразу после `git push` — ещё до того, как GitHub Actions дособирает и запушит новые образы в GHCR.

1. В Dokploy скопируйте **Webhook URL** этого Compose-сервиса (вкладка **Deployments** / **General**).
2. В GitHub откройте **Settings → Secrets and variables → Actions → New repository secret**:
   - **Name:** `DOKPLOY_WEBHOOK_URL`
   - **Value:** скопированный Webhook URL из Dokploy.
3. **Если панель Dokploy находится за Cloudflare Proxy (оранжевое облако):**
   Cloudflare WAF может блокировать POST-запросы от GitHub Actions challenge-страницей (`Just a moment...`). В этом случае либо переведите DNS-запись самой панели Dokploy в **DNS only**, либо добавьте в Cloudflare WAF правило **Skip** для URI Path `/api/deploy/*`.

---

## 6. Первый запуск и администрирование

1. Нажмите **Deploy** в Dokploy и дождитесь завершения деплоя в логах.
2. Проверьте работоспособность:
   - `https://<ваш-домен>/api/v1/health` → `200 OK`
   - `https://<ваш-домен>/runtime-config.js` → содержит ваш домен и `VITE_GOOGLE_CLIENT_ID`
   - `https://<ваш-домен>/` → открывается сайт
3. Создать администратора можно прямо из встроенного терминала Dokploy для контейнера `backend`:
   ```bash
   python -m app.scripts.create_admin \
     --email admin@example.com \
     --password 'StrongPassword123!' \
     --first-name Admin \
     --last-name User
   ```
4. **Откат на предыдущую версию:** в Dokploy → **Environment** замените `IMAGE_TAG=latest` на `IMAGE_TAG=sha-<короткий-хэш-коммита>` (тег можно посмотреть в GitHub Packages) и нажмите **Deploy**.

---

## 7. Локальный pre-commit хук

Поскольку линтеры и проверки типов выполняются локально перед коммитом (а GitHub Actions только собирает образы), включите хуки один раз после клонирования:

```bash
pnpm run setup:hooks
```

При каждом `git commit` хук `.githooks/pre-commit` автоматически проверит только затронутые части:
- изменения в `backend/` → `ruff check`, `ruff format --check`, `ty check app`;
- изменения в `frontend/` → `pnpm --filter frontend run check`.
