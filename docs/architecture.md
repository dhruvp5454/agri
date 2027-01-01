# AgriSathi — system architecture

Describes the system as it is built today, from the code in this repository. Every claim
here has a file behind it; anything that is design intent rather than running code is
labelled **planned**.

## 1. Shape of the system

Two separate applications connected by one documented HTTP API:

```
browser (React + Vite, 84 routes)
        │  JSON over /api/v1/, JWT bearer token, CORS to explicit origins
        ▼
Django 5.2 + Django REST Framework  (backend/config)
        │  ORM
        ▼
SQLite today  ·  PostgreSQL via DATABASE_URL when a multi-user deployment needs it

side doors:
  ESP32 / simulator ── POST /api/v1/irrigation/telemetry/ (device key, no user session)
  AI provider ──────── server-side only, key stays in backend/.env
  weather, mandi ────── outbound HTTPS adapters with honest "unavailable" paths
```

There is no second backend service, no queue, and no WebSocket fan-out in this build.
Redis, Celery and background workers are **planned** — nothing in the code needs them yet,
and adding them before a pilot would be complexity without a driver.

## 2. Backend

36 local Django apps, each holding its own models, serializers, views, URLs, services and
tests. Registered in `backend/config/settings.py:INSTALLED_APPS`; every route is mounted
under one prefix in `backend/config/urls.py` (`path("api/v1/", ...)`).

Grouped by responsibility:

| Layer | Apps | Role |
|---|---|---|
| Identity | `accounts`, `core` | users, profiles, role grants, workspace switching, shared permissions, pagination, error envelope |
| Farm record | `farms`, `crops`, `soil`, `weather`, `irrigation`, `calendar_tasks` | the ownership chain farm → crop, plus the measurements and plans around it |
| Intelligence | `recommendations`, `disease_detection`, `assistant`, `copilot`, `action_planner`, `farm_twin`, `analytics`, `learning` | model-backed advice, all served from `ai_engine/` |
| Commerce | `marketplace`, `orders`, `equipment`, `market_prices`, `farm_finance`, `logistics`, `warehouse`, `cooperatives` | listings, orders, rentals, prices, money, movement, storage, FPO aggregation |
| Public service | `schemes`, `insurance`, `consultations`, `field_operations`, `support`, `notifications`, `community`, `traceability`, `reports`, `planning` | scheme information, expert help, officer visits, grievances, alerts, QR traceability, exports |
| Platform | `dashboards`, `adminpanel`, `audit`, `offline` | aggregated workspace statistics, verification/moderation queues, security trail, offline replay ledger |

`ai_engine/` is not a Django app — it is the library the apps call: dataset loading,
training entry points, artifact loading and inference adapters, with artifacts under
`ai_engine/*/artifacts/`.

### Request path

1. `corsheaders` then the standard Django middleware stack; `AuthenticationMiddleware`
   resolves the session, DRF resolves the JWT.
2. The viewset or `APIView` runs, and DRF permission classes decide access —
   `IsAuthenticated` is the project default (`settings.REST_FRAMEWORK`).
3. Services hold the domain logic (e.g. `irrigation.services.recommend_for_user`,
   `copilot.services`, `market_prices` fetchers). Views stay thin; calculable rules live in
   services so tests can call them without HTTP.
4. Responses go through the project exception handler
   (`core.exceptions.api_exception_handler`), so failures share one envelope:
   `{"success": false, "error": {"code", "message", "errors"}}`.

### Authorisation model

- **Roles are grants, not fields on the user.** `accounts.UserRole` records each
  workspace a person holds, with its own approval state, so one account can be farmer and
  equipment provider. `SELF_SERVICE_ROLES` may be chosen at registration; privileged roles
  (`CONTROLLED_ROLES`) are assigned by an administrator after verification
  (`accounts/models.py`).
- **Workspace access is enforced server-side.** `core.permissions.HasWorkspace` /
  `AnyWorkspace` return a real 403 with a plain-language message. Hiding a menu item in
  React is presentation only; the API does not rely on it.
- **Ownership is enforced per object.** `IsOwner` plus queryset filtering
  (`get_queryset().filter(farmer=request.user)`) means one farmer cannot read another's
  rows by guessing an id. Foreign objects answer 404 rather than confirming existence
  (see `farm_twin/views.py`).
- **Devices authenticate separately.** `irrigation.Device` stores only a hashed key
  (`Device.set_key/check_key`) and the telemetry view clears `authentication_classes`, so a
  device is neither a user nor an admin.
- **Never trust the client for:** role, ownership ids, prices, approval state, or whether a
  reading came from real hardware — the server derives `SensorReading.source` from the
  device's registered mode, not from the payload.

## 3. Frontend

`frontend/src` with 84 routes declared in `App.jsx`: role workspaces (`/dashboard`,
`/buyer`, `/provider`, `/expert`, `/admin`, `/transport`, `/storage`, `/cooperative`,
`/field`, `/support`), feature pages, and public pages (`/`, `/login`, `/register`,
`/forgot-password`, `/reset-password`, `/verify/:code`).

- `services/` is the only place that talks HTTP; components never call `fetch` directly.
- `context/` holds the session and language; `hooks/useApi` standardises loading, empty
  and error states so screens cannot show a fake number while a request is in flight.
- `i18n/` supports `en`, `hi`, `gu`, `mr` (`glossary.LANGUAGE_ORDER`) with per-language
  speech tags, plus `speech.js`/`VoiceControls.jsx` for browser speech recognition and
  synthesis — availability depends on the browser and installed voices, and the UI reports
  when either is missing rather than pretending.
- Charts render from API responses only; there is no seeded dashboard statistics module.

## 4. Data

One relational store. 70 models, 919 persisted fields, generated into
[`database-schema.md`](database-schema.md) by `backend/generate_schema_doc.py` so the
reference cannot drift from `models.py`.

Conventions that hold across the schema:

- `TimeStampedModel` (`core/models.py`) gives `created_at` / `updated_at` to domain rows.
- Ownership is an explicit FK to `auth.User`, not an implied one.
- Monetary amounts are `DecimalField`, never floats.
- `recorded_at` (device clock) is stored separately from `created_at` (server clock), so a
  mis-synchronised node is visible in the data rather than silently corrupting history.
- Anything that can be mistaken for real-world evidence carries a provenance field:
  `SensorReading.source`, `MarketPrice.source`, `assistant.Message.mode`, model version on
  predictions.

Development runs on SQLite (`db.sqlite3`, 20 s busy timeout). `DATABASE_URL` switches the
same migrations to PostgreSQL without touching the schema
(`config/settings.py:_database_config`). `DJANGO_SQLITE_PATH` points a run at a separate
file, which is what keeps demos and parallel checks out of a developer's working database.

## 5. AI subsystem

| Capability | How it actually works | Honest failure mode |
|---|---|---|
| Crop recommendation | RandomForest trained on the bundled public Kaggle `Crop_recommendation.csv` (2,200 rows, 22 crops); artifacts + `model_meta.json` in `ai_engine/crop_recommendation/artifacts/` | if artifacts are missing, the API says so; it does not guess |
| Disease detection | TorchScript image classifier (38 PlantVillage classes, 224×224, frozen ImageNet backbone + linear head) loaded by `ai_engine/disease_detection/predictor.py` | **HTTP 503** when no artifact is installed; history rows store `status="model_unavailable"`; results below 0.40 confidence are flagged for expert review |
| Assistant | Optional provider call (OpenAI-compatible, key server-side only) over `ai_engine/assistant/knowledge.py`, else a labelled knowledge-base answer | answers are tagged `mode=AI` or `mode=FALLBACK` and the fallback is shown as a fallback |
| Copilot brief | Live aggregates over that farmer's own rows | an unreadable source reports `unavailable` with a reason instead of being zeroed |

Full provenance, metrics and limitations are in [`ai-model-card.md`](ai-model-card.md).

## 6. External services

All outbound calls are adapters with an explicit unavailable branch — the platform never
fabricates a reading to fill a gap:

- **Weather** — Open-Meteo forecast API, no key required
  (`weather/services.py`); the response keeps the provider and observation time.
- **Mandi prices** — data.gov.in Agmarknet daily-price resource, needs
  `MARKET_DATA_API_KEY`; without it the endpoint says live prices are unavailable
  (`market_prices/services.py`).
- **AI provider** — optional; configured entirely in backend `.env`.
- **Scheme information** — curated local records with source and last-verified date
  (`schemes`), linking farmers to official portals such as iKhedut rather than claiming to
  submit applications.

Integration policy, per-source status and what a department would need to authorise is in
[`docs/INTEGRATIONS.md`](INTEGRATIONS.md).

## 7. IoT path

`irrigation.Device` (hashed one-time key, `real` vs `simulated` mode) →
`POST /api/v1/irrigation/telemetry/` validated by `TelemetrySerializer` (range-checked,
at least one measurement, timestamp not in the future) → `SensorReading` rows → device
panel and charts in `pages/Irrigation.jsx`. The full wire contract, error codes and
calibration procedure are in [`../hardware/README.md`](../hardware/README.md).

The system **records** pump status and never commands it; the reasoning and the conditions
that would have to be met first are in `hardware/documentation/safety.md`.

## 8. Offline resilience

The queue lives in the browser (`src/services/offline.js`) as a list of real API calls.
`backend/offline` makes replay safe: `SyncBatch` is unique per user by `client_batch_id`
and `SyncMutation` by `client_mutation_id`, so a resend cannot double-apply and a second
device sees the same truth. This is a bounded, honest subset of offline use — the
documentation does not claim the whole app works without a network.

## 9. Security architecture

Server-side only enforcement of authentication, roles and ownership; JWT access/refresh
with rotation; password hashing through Django's validators; anonymous, user, chat and
auth throttle scopes; audit events for sign-in, sign-out, failed login, workspace
grants/denials, verification decisions, account suspension and deletion, listing removal
and report exports; secrets read from `.env` with a per-install generated key fallback and
no production key in the frontend bundle. Details and the outstanding gaps:
[`security-plan.md`](security-plan.md).

## 10. Observability

Django logging, structured error codes, an `/api/v1/` signpost response
(`core.views.service_root`) that answers "is the API port alive" in plain terms,
`/api/v1/admin/ai/health/` for AI-service status, `/api/v1/platform/overview/` for live
service statistics, and admin audit/analytics screens. There is no dedicated `/health/`
endpoint yet, and uptime alerting, error-tracking SaaS and metrics export are **planned**;
no monitoring service is wired into this build.

## 11. OpenAPI

The contract is generated, not transcribed: `GET /api/v1/schema/` (YAML) and
`GET /api/v1/docs/` (Swagger UI), backed by `core.schema.AgriSathiAutoSchema`, 281 paths.
See [`api-documentation.md`](api-documentation.md).

## 12. Known architectural limits

- Single Django process, single database: no horizontal scaling story yet, and the
  development server must never front production (`deployment-guide.md`).
- Throttling uses DRF's default cache — in-memory, so it is per-process until an external
  cache is configured.
- Private media (disease photos) is served from `MEDIA_ROOT` with local permissions; object
  storage with per-user signed URLs is not implemented.
- No CDN, no immutable-infrastructure pipeline, no blue/green deploy path documented yet.
- AgriStack / iKhedut / state AI Stack: adapter-shaped but **not integrated**, and the UI
  does not claim otherwise.
