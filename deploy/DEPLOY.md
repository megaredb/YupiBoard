# YupiBoard — Single-Subdomain VPS Deployment Guide

YupiBoard runs as a self-contained Docker Compose stack ([`compose.prod.yml`](../compose.prod.yml)) that serves **everything on one subdomain** (`https://<your-subdomain>`):

| Path | Upstream | Notes |
| --- | --- | --- |
| `/` | SPA static build | React / Vite bundle served by internal Nginx |
| `/api/` | FastAPI (`backend:8080`) | REST API + SSE streams (`/stream` unbuffered) |
| `/media/` | FastAPI (`backend:8080`) | Persistent Docker volume `media_data` |
| `/share/` | FastAPI (`backend:8080`) | OpenGraph preview pages for shared event links |
| `/.well-known/assetlinks.json` | Static JSON | Generated automatically when `ANDROID_CERT_SHA256` is set |
| `/mailpit/` | Mailpit (`mailpit:8025`) | Optional QA fake-email inbox (`COMPOSE_PROFILES=mailpit`, Basic Auth) |

PostgreSQL and Redis run on an isolated Docker `internal` network with no host ports exposed. Only the internal Nginx gateway (`frontend`) binds to `127.0.0.1:${APP_PORT:-8088}:80`.

---

## 1. First-Time VPS Setup

1. **DNS:** Point an `A` record for your subdomain (e.g. `yupiboard.example.com`) to your VPS IP.
2. **Clone repository:**
   ```bash
   git clone https://github.com/megaredb/YupiBoard.git yupiboard
   cd yupiboard
   ```
3. **Create `.env`:**
   ```bash
   cp .env.prod.example .env
   ```
   Fill in:
   - `DOMAIN=yupiboard.example.com`
   - `CORS_ORIGINS=["https://yupiboard.example.com"]`
   - `FRONTEND_URL=https://yupiboard.example.com`
   - `MEDIA_BASE_URL=https://yupiboard.example.com/media`
   - `POSTGRES_PASSWORD` (strong password)
   - `SECRET_KEY` (generate via `openssl rand -hex 32`)
   - `MAILPIT_UI_AUTH=qa:<strong-password>` (or switch to Option B real SMTP)
   - `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`
   - `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`
   - `ANDROID_CERT_SHA256` (optional, for Android App Links)
4. **Firebase Push Notifications (optional):**
   Place your Firebase Admin SDK JSON file at:
   ```bash
   mkdir -p secrets
   cp /path/to/firebase-adminsdk.json secrets/firebase-adminsdk.json
   ```
5. **Configure external integrations:**
   - **Google Cloud Console (OAuth 2.0 Web Client):** add `https://<your-subdomain>` to *Authorized JavaScript origins*.
   - **Stripe Dashboard → Webhooks:** add endpoint `https://<your-subdomain>/api/v1/promotions/webhook` listening to `checkout.session.completed` and `checkout.session.expired`, then copy the signing secret into `STRIPE_WEBHOOK_SECRET`.

---

## 2. Configure Existing VPS Nginx (TLS Termination)

### Option A — Nginx runs directly on the VPS host
Copy [`deploy/nginx-host.conf.example`](./nginx-host.conf.example) into `/etc/nginx/sites-available/yupiboard.conf`, replace `yupiboard.example.com` and certificate paths (or run `certbot --nginx -d yupiboard.example.com`), then reload:
```bash
sudo ln -s /etc/nginx/sites-available/yupiboard.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

### Option B — Nginx runs inside another Docker container on the VPS
Attach `frontend` to your existing reverse proxy's Docker network (for example `proxy_net`) using a local untracked override file `compose.proxy.override.yml` on the VPS (`./scripts/deploy.sh` picks it up automatically):
```yaml
services:
  frontend:
    container_name: yupiboard-frontend
    networks:
      - app
      - proxy_net

networks:
  proxy_net:
    external: true
```
Then in your Dockerized Nginx config, use [`deploy/nginx-host.conf.example`](./nginx-host.conf.example) with `http://yupiboard-frontend:80` instead of `http://127.0.0.1:8088`.

---

## 3. One-Command Deploy & Updates

Initial deploy (builds images, runs Alembic migrations, starts services, waits for `/api/v1/health`):
```bash
./scripts/deploy.sh
```

Subsequent updates after pushing to `main`:
```bash
./scripts/deploy.sh
```

Useful flags:
- `./scripts/deploy.sh --create-admin` — create or promote an administrator account interactively.
- `./scripts/deploy.sh --seed` — populate realistic QA demo data (skips if users already exist).
- `./scripts/deploy.sh --reseed` — wipe & re-seed QA demo data (**destructive**, QA only!).
- `./scripts/deploy.sh --no-pull` — deploy current local checkout without `git pull`.

Or run admin creation / seeding standalone anytime:
```bash
docker compose -f compose.prod.yml exec backend python -m app.scripts.create_admin \
  --email admin@example.com --password 'StrongPassword123!' --first-name Admin --last-name User
```

---

## 4. Fake Email (Mailpit) vs Real SMTP

- **Staging / QA (default):** `COMPOSE_PROFILES=mailpit` starts Mailpit automatically. All outgoing emails (verification links, password resets, email changes) are captured and visible at `https://<your-subdomain>/mailpit/` (protected by Basic Auth from `MAILPIT_UI_AUTH`).
- **Switching to real SMTP:** edit `.env`, comment out the Mailpit lines, set `COMPOSE_PROFILES=` and your SMTP credentials (`MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_STARTTLS=true`), then run `./scripts/deploy.sh --no-pull`. Mailpit will be removed automatically (`--remove-orphans`).

---

## 5. Building an Android APK for This Subdomain

On your dev machine (with Android SDK & JDK installed):
```bash
pnpm android:build:staging https://yupiboard.example.com
# or for a signed release APK:
pnpm android:build:staging https://yupiboard.example.com --release
```
This configures `VITE_API_BASE_URL`, `VITE_PUBLIC_WEB_URL`, Capacitor's WebView `hostname`, and Android App Links `appLinkHost` to match your subdomain without altering your local `.env`. Release APKs are signed with the committed debug key unless `frontend/android/keystore.properties` is set up. `pnpm android:build:prod` is the release build for `https://yupiboard.hedgehog-inc.one`.
