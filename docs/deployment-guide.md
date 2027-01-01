# AgriSathi — deployment guide

How to take this codebase from `python manage.py runserver` on a laptop to a server that
other people can use. Everything below is written against the code as it stands in this
build; each step names the file or setting that makes it true, and anything that is *not*
yet in place is stated as a gap instead of quietly assumed.

> **The three rules that decide whether a deployment is honest.**
> 1. `DJANGO_DEBUG=false`. Django's development server is not a web server and never
>    becomes one by being left running on a public machine.
> 2. `DJANGO_SECRET_KEY` and every API key live in the environment, never in the
>    repository and never in the React bundle.
> 3. SQLite is a single-writer file. It is fine for one user or a demo; it is the wrong
>    answer for a district. Use PostgreSQL (`DATABASE_URL`) as soon as more than one
>    person signs in.

---

## 1. Current posture, stated plainly

| Concern | Today | Evidence |
|---|---|---|
| Web server | Django `runserver`, via `Run-AgriSathi.bat` | the `.bat` starts `manage.py runserver 8000` and `npm run dev` |
| Database | SQLite at `backend/db.sqlite3` unless `DATABASE_URL` is set | `_database_config()` in [config/settings.py:163](../backend/config/settings.py#L163) |
| Static files | `STATIC_ROOT = BASE_DIR / "staticfiles"`; **no** whitenoise dependency | `requirements.txt` has no `whitenoise` |
| Media (uploaded images, PDFs) | `MEDIA_ROOT = BASE_DIR / "media"`, served by Django **only in DEBUG** | the `if settings.DEBUG:` block in [config/urls.py](../backend/config/urls.py) |
| TLS | Not configured here — must terminate at a proxy | `SECURE_PROXY_SSL_HEADER` reads `HTTP_X_FORWARDED_PROTO` when `DEBUG` is off |
| Process manager / containers | None committed (no Dockerfile, no Procfile, no systemd unit) | repository root listing |
| Backups | Manual only; no scheduled job, no restore drill | see §7 |
| Health check | `/api/v1/` returns a signpost; `/api/v1/admin/ai/health/` reports model and AI-key state | `core.views.service_root`, `adminpanel` |

So this project is **deployment-ready in configuration** (env-driven secrets, security
headers that switch on with `DEBUG`, Postgres support, OpenAPI schema) but **not
deployment-ready in operations** (no container, no managed TLS, no backup automation).
Both halves are described below.

---

## 2. Choosing a target size

| Stage | Users | Database | Static + media | Process | Realistic host |
|---|---|---|---|---|---|
| Demo / college viva | 1–5 on a LAN | SQLite (default) | Django in DEBUG | `runserver` | the developer laptop — the `.bat` is enough |
| Small pilot, one village cluster | 50–500 registered | PostgreSQL 16 | nginx | gunicorn, 3–4 workers | 2 vCPU / 4 GB VPS inside India |
| District service | thousands | PostgreSQL, managed, PITR backups | nginx or object storage | gunicorn behind nginx, ≥2 machines | state/central hosting with a signed security review |

Do not present the demo row as if it were the pilot row. The difference is the database,
TLS, and someone being on call.

---

## 3. Backend: production settings

### 3.1 Environment variables

Copy `backend/.env.example` to `.env` outside the web root (or set real environment
variables in the process manager). Values that must change for any deployment:

```ini
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=<64+ random characters, generated per environment>
DJANGO_ALLOWED_HOSTS=agrisathi.example.gov.in
FRONTEND_URL=https://agrisathi.example.gov.in
DATABASE_URL=postgresql://agrisathi:<pw>@127.0.0.1:5432/agrisathi
DB_CONN_MAX_AGE=60
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=<smtp host>  EMAIL_PORT=587  EMAIL_HOST_USER=<user>  EMAIL_HOST_PASSWORD=<pw>
DEFAULT_FROM_EMAIL=AgriSathi <no-reply@agrisathi.example>
TRACE_PUBLIC_BASE_URL=https://agrisathi.example.gov.in
```

Generating a key: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`.
If `DJANGO_SECRET_KEY` is unset or still a placeholder, `settings.py` writes one to
`backend/.secret_key` — convenient for development, but on a server that file is a secret:
it must not be world-readable and must be backed up, because losing it invalidates every
session and every JWT.

Rotating the key logs everyone out; SimpleJWT tokens are signed with it, so plan rotation
as a maintenance window, not a surprise.

### 3.2 What switches on automatically when `DEBUG=false`

From [config/settings.py:304-316](../backend/config/settings.py#L304-L316):

- `SECURE_SSL_REDIRECT` (set `SECURE_SSL_REDIRECT=false` only if TLS terminates before
  Django *and* you have verified the proxy sets `X-Forwarded-Proto`)
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`
- `SECURE_HSTS_SECONDS=31536000` with subdomains; `SECURE_HSTS_PRELOAD` stays off
  deliberately (preload is a one-way door that requires the whole domain family to be HTTPS-only)
- `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SESSION_COOKIE_HTTPONLY`,
  `SAMESITE=Lax` for both cookies

Always-on: `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS=DENY`, CORS locked to
`FRONTEND_URL`.

**Two things a proxy must still provide:** a Content-Security-Policy header (not set in
Django today — see `docs/security-plan.md` §9) and real client-IP forwarding if you want
meaningful logs.

Verify with Django's own audit before going live, and read the output rather than
suppressing it:

```
python manage.py check --deploy
```

### 3.3 Install, migrate, collect

```bash
python -m venv /srv/agrisathi-venv
/srv/agrisathi-venv/bin/pip install -r backend/requirements.txt
/srv/agrisathi-venv/bin/pip install "psycopg[binary]>=3.2" gunicorn
cd backend
/srv/agrisathi-venv/bin/python manage.py migrate
/srv/agrisathi-venv/bin/python manage.py collectstatic --noinput
/srv/agrisathi-venv/bin/python manage.py createsuperuser
```

`collectstatic` writes to `backend/staticfiles/` — that directory must be served by nginx,
because Django will not serve it once `DEBUG` is off.

Reference data commands, all idempotent and safe to re-run:

| Command | Purpose |
|---|---|
| `manage.py seed_roles` | the ten workspace role definitions |
| `manage.py seed_schemes` | scheme catalogue, each row keeps its official source and last-verified date |
| `manage.py seed_market_prices` | sample mandi rows, labelled as sample data |
| `manage.py seed_learning` | articles |
| `manage.py seed_demo` / `seed_wave3` | demo accounts and wave-3 records — **development only; never run on a production database** |
| `manage.py generate_weather_alerts` | creates alert rows from stored weather; run from cron if the alerts page should have content |

### 3.4 Run it

```bash
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 4 --timeout 60 \
  --access-logfile /var/log/agrisathi/access.log --error-logfile /var/log/agrisathi/error.log
```

Keep it alive with systemd (`Restart=always`, `User=agrisathi`, read `EnvironmentFile=`
from the `.env` path, and `ProtectSystem=full`). `config/asgi.py` exists but the app is
synchronous today, so WSGI + gunicorn is the simpler choice.

Known concurrency caveat: `DEFAULT_THROTTLE_RATES` uses DRF's default in-memory cache and
there is no `CACHES` setting in `config/settings.py`. With more than one worker process,
each worker counts requests separately, so the effective anonymous limit is `60/min ×
workers`. If the throttles matter for a real deployment, add a shared cache backend
(Redis or `DatabaseCache`) before quoting the numbers to anyone.

### 3.5 nginx

```nginx
server {
  listen 443 ssl http2;
  server_name agrisathi.example.gov.in;
  ssl_certificate     /etc/letsencrypt/live/agrisathi.example.gov.in/fullchain.pem;
  ssl_certificate_key /etc/letsencrypt/live/agrisathi.example.gov.in/privkey.pem;

  client_max_body_size 12m;      # consultation attachments are capped at 10 MB in the serializer

  location /api/       { proxy_pass http://127.0.0.1:8000; include snippet-proxy-headers; }
  location /django/admin/ { proxy_pass http://127.0.0.1:8000; include snippet-proxy-headers; }
  location /static/    { alias /srv/agrisathi/backend/staticfiles/; access_log off; }
  location /media/     { alias /srv/agrisathi/backend/media/; access_log off; }

  location / { root /srv/agrisathi/frontend/dist; try_files $uri /index.html; }
}
server { listen 80; server_name agrisathi.example.gov.in; return 301 https://$host$request_uri; }
```

`snippet-proxy-headers` must set `X-Forwarded-Proto https` (the settings file trusts that
header) and `X-Forwarded-For`/`Host`. The `try_files $uri /index.html;` line is not
optional: React uses `BrowserRouter`, so `/verify/<code>`, `/dashboard`, `/admin/audit` and
every other deep link must fall through to `index.html` instead of returning 404.

Uploaded media contains farmer photos and consultation documents. Serve `/media/` from the
same machine or an access-controlled bucket; do not put it behind a public CDN until the
retention and naming questions in `docs/privacy-plan.md` are settled.

---

## 4. Frontend

`VITE_API_BASE_URL` is read at **build** time and inlined into the bundle
([frontend/src/services/api.js:3](../frontend/src/services/api.js)); it defaults to
`http://localhost:8000/api/v1`. So:

```bash
cd frontend
npm ci
printf 'VITE_API_BASE_URL=https://agrisathi.example.gov.in/api/v1\n' > .env.production
npm run build            # -> frontend/dist
```

Copy `dist/` to the path nginx serves. Consequences worth knowing:

- Changing the API origin requires a rebuild, not a restart.
- Nothing secret may go in a `VITE_*` variable — the whole file ends up in public
  JavaScript. That is why `OPENAI_API_KEY` is only ever read by Django
  (`config/settings.py` §"AI / external integrations") and the browser never sees it.
- Tokens live in `localStorage` (`agrisathi_access`, `agrisathi_refresh`), which survives a
  rebuild but is readable to any script on the page. It is a known, documented trade-off of
  this SPA; a CSP and shorter access lifetimes are the mitigations, and both are listed as
  open items in `docs/security-plan.md`.

---

## 5. AI model files on the server

The API degrades honestly when a model is missing, so decide before deployment which
experience you are shipping.

| Capability | Needs present | Behaviour without it |
|---|---|---|
| Crop recommendation | `backend/ai_engine/crop_recommendation/artifacts/*.joblib` + scikit-learn | labelled unavailable response, not a made-up crop list |
| Disease detection | `backend/ai_engine/disease_detection/artifacts/disease_model.pt` **and `torch` installed** (TorchScript) | HTTP 503 with `status="model_unavailable"` |
| Assistant | `OPENAI_API_KEY` | knowledge-base answer marked `mode="fallback"` in the UI and in storage |

`torch` is deliberately commented out in `requirements.txt`; if the disease classifier is
part of the offer, uncomment it, retrain with `manage.py train_disease_model` (see
`docs/ai-model-card.md` for what the current artifact's numbers do and do not prove), and
verify on the server with `manage.py doctor_disease_model`. Record the outcome in the
pilot report, not in marketing text.

---

## 6. A containerised variant (optional, not committed in this build)

No Dockerfile exists in this repository. If you want one, the shape that matches the code:

```dockerfile
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt "psycopg[binary]>=3.2" gunicorn
COPY backend/ ./
RUN python manage.py collectstatic --noinput
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4"]
```

with a second stage for `npm run build`, a `docker-compose.yml` adding `postgres:16`, and a
named volume for `/app/media`. Ship the schema, not the data, in an image: `/api/v1/schema/`
should be generated in CI and the YAML archived with the release, because the API
documentation in `docs/api-documentation.md` counts paths from exactly that file.

---

## 7. Backups, monitoring, updates

**Backups (gap: nothing automated today).**
- PostgreSQL: `pg_dump -Fc agrisathi > backup.dump` nightly; test a restore
  (`pg_restore --list`) at least monthly. Point-in-time recovery needs WAL archiving, which
  is a hosting decision, not a code change.
- SQLite: stop writing, then copy `backend/db.sqlite3` **and** `backend/.secret_key`
  together — a database without its signing key is fine, but a `.secret_key` without its
  refresh-token blacklist rows is a support ticket.
- `backend/media/` is part of the backup. Images referenced by crop lots and disease checks
  have no other copy.
- Keep at least one off-server copy. A backup that lives next to the disk it protects is not
  a backup.

**Monitoring (gap: no external APM).** Django logs to stdout/stderr; nginx logs the request
line. Useful first signals without new infrastructure: the audit trail
(`/api/v1/audit/summary/`, `/admin/audit` in React) for authentication anomalies, and
`/api/v1/admin/ai/health/` for model/key state. Add uptime monitoring before a pilot — the
offline sync centre is designed to survive an outage, but only if someone notices it.

**Updates.** Standard Django order, and it is the same on both database engines:

```bash
git pull && pip install -r backend/requirements.txt
python manage.py makemigrations --check --dry-run   # must print "No changes detected"
python manage.py migrate
python manage.py collectstatic --noinput
npm ci && npm run build
systemctl restart agrisathi && nginx -s reload
```

`manage.py test` in CI before merging, and take a backup immediately before `migrate` on a
production database. This build carries 92 migration files across 37 apps; migrations are
forward-only in practice, so a schema change on a live system is planned with a rollback
copy, not with `migrate app zero` hope.

---

## 8. Pre-launch checklist

Ordered so that the first items are the ones that embarrass a project in front of a
department.

- [ ] `DJANGO_DEBUG=false` and `check --deploy` reviewed (the HSTS-preload advisory is the
      only expected finding in this build)
- [ ] `DJANGO_ALLOWED_HOSTS` exact; no `*`
- [ ] HTTPS reachable, HTTP redirects, valid certificate, and the proxy sets
      `X-Forwarded-Proto`
- [ ] `DATABASE_URL` points at PostgreSQL; SQLite is not used past the demo stage
- [ ] Superuser exists with a strong password; default seeded accounts from `seed_demo` are
      **not** present on a production database
- [ ] SMTP configured and a password reset actually arrives (the console backend prints the
      link instead of sending it — a farmer who cannot reset a password cannot use the app)
- [ ] `collectstatic` done and `/static/` served by nginx; deep link `https://host/verify/ANY`
      returns the SPA, not 404
- [ ] Backup job exists **and a restore has been performed once, on paper dated**
- [ ] Model artifacts and the AI key state match what the proposal claims; anything absent is
      described as absent
- [ ] Retention, consent text and the account-closure path reviewed against
      `docs/privacy-plan.md` — those documents list items not yet implemented
- [ ] Rate-limit/cache decision documented (see §3.4 multi-worker caveat)
- [ ] CSP and the other open security items either implemented or listed as known gaps with
      owners, per `docs/security-plan.md` §9
- [ ] Someone is named as responsible for the server, and farmers have a phone number to call
      when it is down

## 9. Related documents

`docs/architecture.md` (what runs where) · `docs/security-plan.md` · `docs/privacy-plan.md`
· `docs/deployment-guide.md` is this file · `docs/api-documentation.md` ·
`docs/database-schema.md` · `docs/ai-model-card.md` · `docs/pilot-plan.md` ·
`docs/FEATURE_STATUS.md` · `hardware/README.md` (device fleet notes)
