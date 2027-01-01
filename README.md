# AgriSathi 🌱 — Growing Smarter, Together

A full-stack agriculture platform with ten role dashboards — farmer, buyer, equipment
provider, transporter, warehouse operator, FPO/cooperative manager, agricultural expert,
field officer, support staff and administrator — on one login, one Django REST API and one
SQLite database. The farmer workspace covers farm and crop records, a trained ML crop
recommendation model, plant-disease detection, an AI farming assistant, weather and alerts,
soil health, smart irrigation, tasks, mandi prices, a produce marketplace with orders,
equipment rental, transport booking, cold/ambient storage, cooperative membership and bulk
trading, farm finance with profit/loss analytics, government schemes, a learning
center, community and expert consultations, notifications and downloadable reports. On top of that
sits a planning and protection layer: an **AI Farm Copilot** that turns this account's own records
into one daily brief, a **crop insurance and claim tracker**, a **risk and yield planner** whose
projection band is arithmetic over the farmer's own harvest records, **produce traceability with
scannable QR codes** and a public verification page that needs no account, and an **offline sync
centre** that holds the mutations a device queued without a signal and records the outcome of each
one. Administrators get a platform dashboard and an append-only **audit log** of sign-ins, refused
workspace attempts and role grants. A **Smart Farm Digital Twin** draws each farm from the
account's own records, and registered **sensor devices** can post soil-moisture, temperature and
humidity readings over an authenticated ingestion endpoint. Every account can save **delivery
addresses**, ask sellers **product questions**, review a completed produce order or machinery
rental, and manage a password, a reset link and a closure request without an administrator's help.
The interface ships in **English, Hindi, Gujarati and Marathi**, with light, dark and system
appearance. Every other workspace gets its own dashboard, its own sidebar and its own colour, and
Django enforces which endpoints every workspace may reach.

**Stack:** React 18 + Vite + Tailwind CSS + React Router + Axios + Recharts · Python + Django +
Django REST Framework + SimpleJWT · SQLite · pandas / NumPy / scikit-learn / Pillow / qrcode / ReportLab.

> **Honesty guarantees baked in.** No page shows fabricated farmer statistics. Data that needs an
> external API key or a trained model shows an explicit "not configured / not trained" state
> instead of pretending to work. Sample data (mandi prices, schemes, articles) is labelled with its
> source and date. Advisory content is guidance, not a substitute for a soil lab, an agronomist, or
> official weather warnings.

---

## 1. Prerequisites (Windows)

| Requirement | Version | Check |
|---|---|---|
| Python | 3.11 – 3.14 (built and tested on 3.14) | `python --version` |
| Node.js | 18 or newer (tested on 24) | `node --version` |
| npm | ships with Node | `npm --version` |

MongoDB is **not** required. The live database is SQLite; `backend/export_to_mongo.py` is an optional
one-way export for anyone who wants the data in Mongo.

## 2. Project layout

```
AgriSathi/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example            # copy to .env
│   ├── export_to_mongo.py      # optional SQLite -> MongoDB export
│   ├── config/                 # settings, urls, wsgi/asgi
│   ├── core/                   # shared base model, permissions, errors, pagination
│   ├── accounts/ farms/ crops/ recommendations/ assistant/ disease_detection/
│   ├── weather/ soil/ irrigation/ calendar_tasks/ market_prices/
│   ├── marketplace/ orders/ equipment/ farm_finance/ analytics/
│   ├── schemes/ learning/ community/ consultations/ notifications/ reports/
│   ├── logistics/ warehouse/ cooperatives/ field_operations/ support/
│   │                             # the service workspaces: transport, storage, FPO, field, tickets
│   ├── insurance/ traceability/ planning/ copilot/ offline/
│   │                             # protection & planning: claims, QR lots, yield plans,
│   │                             #   the daily brief, and the offline mutation queue
│   ├── action_planner/           # the AI Farm Action Planner: documented rules over your own rows,
│   │                             #   accept → real calendar task → outcome you record
│   ├── audit/                    # append-only trail of sign-ins, refusals and role grants (admin reads it)
│   ├── dashboards/             # one aggregate payload per role workspace
│   ├── ai_engine/              # datasets, training + inference code, model artifacts
│   └── media/                  # uploaded images (gitignored)
├── frontend/
│   ├── package.json
│   ├── vite.config.js  tailwind.config.js
│   └── src/
│       ├── main.jsx  App.jsx
│       ├── pages/       # one page per feature
│       ├── pages/dashboards/   # farmer, buyer, provider, expert, admin workspaces
│       ├── services/    # Axios API layer
│       ├── components/ui.jsx  # shared design system
│       ├── layouts/     # sidebar shell + one navigation map per workspace
│       ├── context/     # AuthContext (roles, workspace switch), ToastContext
│       ├── routes/      # ProtectedRoute, PublicOnlyRoute, WorkspaceRoute
│       ├── hooks/       # useApi, useList, useDebounced
│       └── utils/       # formatting, constants
├── docs/
│   ├── FEATURE_MAP.md          # feature → API → page mapping
│   ├── FEATURE_STATUS.md       # every capability labelled implemented-tested / unverified / in progress / planned
│   ├── INTEGRATIONS.md         # what needs an API key or a trained model
│   ├── architecture.md         # the system as it is built today
│   ├── database-schema.md      # generated from the live model registry (70 models)
│   ├── api-documentation.md    # conventions + the 44 endpoint groups; live spec at /api/v1/docs/
│   ├── security-plan.md        # what is enforced, and the open remediation list
│   ├── privacy-plan.md         # data collected, rights, proposed retention
│   ├── ai-model-card.md        # training data, measured metrics, known limits
│   ├── deployment-guide.md     # from runserver to gunicorn + nginx + PostgreSQL
│   ├── pilot-plan.md           # how to test it with real farmers, and what stops the pilot
│   ├── user-manual-en.md / user-manual-gu.md   # for a farmer, in their language
│   ├── EXISTING_PROJECT_AUDIT.md  # the 2026-10-22 audit, kept for the record
│   └── screenshots/            # dashboard states
├── hardware/
│   ├── firmware/agrisathi_esp32.ino   # ESP32 telemetry node (sends only — no pump command)
│   ├── gateway/simulate_device.py     # desktop device simulator, stdlib only
│   ├── protocols/telemetry-v1.md      # the exact wire contract + error codes
│   └── documentation/         # wiring, calibration, safety, bill of materials
├── Run-AgriSathi.bat           # Windows one-click start (opens both servers + browser)
├── CONVENTIONS.md              # backend architecture rules
└── FRONTEND-CONVENTIONS.md     # frontend architecture rules
```

## 3. Backend setup (PowerShell)

```powershell
cd C:\path\to\AgriSathi\backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

Copy-Item .env.example .env
# optional: edit .env and add OPENAI_API_KEY / MARKET_DATA_API_KEY

python manage.py migrate          # migrations are committed; no makemigrations needed

python manage.py seed_demo        # optional demo farmer + records (login: demo / DemoPass!234)
python manage.py seed_roles       # one account per workspace (add --with-network for their rows)
python manage.py seed_wave3       # insurance, trace lots, yield plans, copilot briefs, sync queue
python manage.py createsuperuser  # Django admin login

python manage.py runserver 8000
```

Password-reset emails use Django's console backend by default: the message, including the reset
link, prints in the runserver window. No SMTP account is needed for local use. For a real
deployment set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and the `EMAIL_*`
values in `backend/.env` (see `.env.example`). The link expires after `PASSWORD_RESET_TIMEOUT`
seconds (default 3600).

**This archive already contains a seeded `backend/db.sqlite3`** (all migrations applied, one demo
farmer `demo / DemoPass!234` with farms, crops, tasks, soil tests, ledger entries, mandi prices,
schemes and articles, every workspace account from `seed_roles --with-queue --with-network`:
`buyer`, `trans`, `storage`, `fpo`, `officer`, `support`, `expert` and `admin`, each with the rows
their dashboards count, and the wave-3 rows from `seed_wave3`: 2 insurance policies with 4 claims in
4 different states, 4 trace lots (2 published, 1 draft, 1 withdrawn) carrying 10 journey stages and
6 recorded scans, 3 active season plans with harvest entries and risk flags, 2 saved copilot briefs,
and 2 sync batches whose mutations include one still queued). You can skip `migrate`, `seed_demo`,
`seed_roles` and `seed_wave3` and log in immediately.
Delete the file and re-run the commands above for a clean start — `seed_wave3` expects `seed_demo`
and `seed_roles` to have run first, and it writes through the same service functions the API uses,
so a claim timeline, a trace code or a yield projection in this file is what the product itself
produced, not text typed into a table.

The Action Planner ships two migrations — `action_planner/0001_initial` (the `FarmAction` table) and
`notifications/0003_alter_notification_category`, which only widens the `category` choices to add
`planner`. `python manage.py migrate` applies them; nothing seeds a plan — the suggestions are
derived from the account's own rows the first time `/planner` reads or regenerates the plan, so an
account with no records sees an empty plan with the missing-data list rather than sample advice.

Both trained model artifacts ship in this archive — `backend/ai_engine/crop_recommendation/artifacts/*`
— so crop recommendation works immediately, and `backend/ai_engine/disease_detection/artifacts/`
holds the TorchScript `disease_model.pt`, so disease detection works too (it needs PyTorch installed;
without it the endpoint honestly answers 503). The binaries are gitignored as large files, so after a
fresh `git clone` run `python manage.py train_crop_model` (~20 seconds); retraining the disease
classifier needs the PlantVillage images and PyTorch, per §6.

Backend runs at **http://127.0.0.1:8000/**, API at **http://127.0.0.1:8000/api/v1/**, admin at
**http://127.0.0.1:8000/django/admin/**.

Two ports, two jobs — this is the single most common point of confusion:

| URL | What it is |
|---|---|
| **http://localhost:5173** | The AgriSathi website. This is what you open. |
| http://127.0.0.1:8000/ | JSON API signpost only — it deliberately has no homepage. |
| http://127.0.0.1:8000/api/v1/docs/ | **Interactive API reference** (Swagger UI, generated from the code by drf-spectacular). |
| http://127.0.0.1:8000/api/v1/schema/ | The same spec as one OpenAPI 3 YAML file — hand this to whoever integrates with you. |
| http://127.0.0.1:8000/django/admin/ | Django admin (staff: schemes, articles, moderation). |

Open `http://127.0.0.1:8000/` in a browser and it tells you the same thing in HTML, with a link to 5173.

### Which database, and why it is a setting and not a rewrite

The engine is chosen from the environment by `_database_config()` in `config/settings.py`;
the models, migrations and every API response are identical on both.

| `DATABASE_URL` | Result |
|---|---|
| empty (the default) | SQLite at `backend/db.sqlite3` — the file shipped in this archive |
| `postgresql://user:pw@host:5432/name` | PostgreSQL, with `DB_CONN_MAX_AGE` connection reuse (default 60s) |

Switching engines does **not** move existing rows: export with `dumpdata`, re-migrate, load with
`loaddata` (or restore a `pg_dump` of an already-migrated schema). Install the driver only when
you use PostgreSQL: `pip install "psycopg[binary]>=3.2"`.

Two more environment levers, both aimed at not touching anyone's real data:

- `DJANGO_SQLITE_PATH=/tmp/agrisathi-demo.sqlite3` points a whole run at another file. The
  hardware simulator walkthrough and any second concurrent server use it, so neither writes into
  `backend/db.sqlite3`.
- `DJANGO_TEST_DB_NAME` gives a parallel test run its own throwaway SQLite database.
  Django's own temporary test database is never the shipped file either way.

`docs/deployment-guide.md` covers the production shape of all this — gunicorn behind nginx,
`collectstatic`, `SECURE_*` headers that switch on by themselves when `DJANGO_DEBUG=false`, and
the backup procedure that has not yet been performed once.

### Regenerating the machine-written documents

```powershell
cd C:\path\to\AgriSathi\backend
.\.venv\Scripts\Activate.ps1
python manage.py spectacular --file openapi.yaml   # the spec behind /api/v1/docs/
python generate_schema_doc.py                      # rewrites docs/database-schema.md
```

`docs/database-schema.md` is generated from the live model registry, so it cannot drift from
`models.py` unless someone forgets to re-run it. `openapi.yaml` is the checked-in copy of the
spec; the counts quoted in `docs/api-documentation.md` (281 paths, 411 operations, 0 errors)
come from it. Do **not** add `--fail-on-warn` to that command: generation finishes with 481
cosmetic enum-naming warnings that are explained in `docs/api-documentation.md` §1, and the flag
would turn a correct schema into a failed command.

### Sensor hardware

`hardware/` holds the ESP32 firmware, the wire contract (`hardware/protocols/telemetry-v1.md`),
a stdlib-only desktop simulator, and the wiring/calibration/safety notes. Start with
`hardware/README.md`. Readings arrive at the one unauthenticated-session endpoint in the API,
`POST /api/v1/irrigation/telemetry/`, which is keyed by `device_id` + `X-Device-Key`. The
firmware has been written and reviewed but **never compiled or flashed on a board** — say so to
anyone who asks for a demonstration.

### One-click start (Windows)


Double-click **`Run-AgriSathi.bat`** in the `AgriSathi` folder. It opens the backend and the frontend in
two separate Command Prompt windows and then launches http://localhost:5173. Keep both windows open.

```
No Python virtual environment found.
```
means neither `..\venv` nor `backend\.venv` exists — run the five backend setup commands above once,
then double-click again.

If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

## 4. Frontend setup (second terminal)

```powershell
cd C:\path\to\AgriSathi\frontend

npm install
Copy-Item .env.example .env       # VITE_API_BASE_URL=http://localhost:8000/api/v1
npm run dev
```

Open **http://localhost:5173**. Production build: `npm run build` (output in `frontend/dist`).
Tests: `npm test` — 205 vitest tests, no Django server needed (§8).

## 5. Role workspaces: who sees what

One login page, one account, and the dashboard that account is approved for. A user can hold
several workspaces at once and switch between them; the switch is a server-side setting, not a
client-side repaint.

| Workspace | Route | Opens | What it is for |
|---|---|---|---|
| Farmer | `/dashboard` | default for every account | farm records, advisory, irrigation, finance, listings, bookings, transport and storage |
| Buyer | `/buyer` | `buyer` | browse produce, mandi prices, raise and track purchase orders |
| Equipment provider | `/provider` | `equipment` | list machinery, answer booking requests, track rental income |
| Transporter | `/transport` | `transporter` | list vehicles with a published tariff, accept trip requests, move loads to delivered |
| Warehouse operator | `/storage` | `warehouse` | list godowns and cold rooms, decide deposit requests, check loads in and release them |
| FPO / cooperative manager | `/cooperative` | `cooperative` | run societies, approve members, raise bulk input asks and publish bulk sale offers |
| Agricultural expert | `/expert` | `expert` | claim the farmer consultation queue, answer requests, publish articles |
| Field officer | `/field` | `field_officer` | schedule village visits, record crop observations, work the follow-up list |
| Support staff | `/support` | `support` | answer the ticket queue, request information, keep internal notes |
| Administrator | `/admin` | `admin` | platform-wide counts for every workspace, pending verifications, AI fallback share, deep links into `/django/admin/` |

Every dashboard page also has the screens behind it: `/transport/fleet`, `/transport/market`,
`/transport/trips`, `/storage/facilities`, `/storage/market`, `/storage/bookings`,
`/cooperative/societies`, `/cooperative/members`, `/cooperative/bulk`, `/field/visits`,
`/field/observations`, `/field/follow-ups`, `/support/tickets` and `/help` (a ticket any
signed-in user can raise against the platform, from any workspace). Three more screens belong to a
single workspace: `/provider/maintenance` (service history and cost for the provider's own
machines), `/provider/reviews` (rental reviews and the owner's replies) and `/expert/profile`
(the expert's public headline, bio, languages, weekly availability and request capacity). Any
signed-in account can keep `/addresses` (delivery addresses), `/inquiries` (buyer questions and
seller answers on produce listings) and `/settings` (appearance, language, password and account
closure).

The farmer workspace also carries a **Protect, Plan & Twin** group, and one screen is public:

| Screen | Route | What it actually reads |
|---|---|---|
| Smart Farm Digital Twin | `/twin` | a read-only schematic of this account's farms: tiles sized by the crop area the farmer recorded, growth stages derived from sowing and expected-harvest dates, task pressure, recorded cost, saved crop-health rows and record gaps. A tile with no recorded area stays a labelled placeholder, the API's `limitations` list is printed verbatim, and opening a tile reads the stored plan without regenerating it |
| AI Farm Action Planner | `/planner` | documented agricultural rules applied to this account's own soil tests, crop dates, tasks, cached forecasts, irrigation schedules and ledger; every card carries its reason, the figures behind it, a cost range taken from what the farmer paid (or an explicit "no cost figure"), a confidence level with a stated basis, and accept / schedule / dismiss buttons. Accepting writes a real `FarmTask`; scoring it later writes an outcome the next plan quotes back |
| AI Farm Copilot | `/copilot` | one brief built from this account's own tasks, weather alerts, crops and records; the payload states its `mode` (`"rules"` or `"ai"`) and names the model when one wrote the optional summary paragraph |
| Risk & Yield Planner | `/planning` | the account's season plans, a yield projection with a low/high band that is arithmetic over the farmer's own harvest records (never a trained model), live risk flags and a plan-versus-actual compare |
| Crop Insurance | `/insurance` | the account's policies, cover windows and premium records |
| Claim Tracker | `/insurance/claims` | claim status timeline; a farmer can submit and withdraw, only an administrator can request review, settle, decline or close |
| Claim Evidence | `/insurance/documents` | uploaded files; for anyone who is not a platform admin the queryset is hard-filtered to claims the caller owns |
| Crop Traceability | `/trace`, `/trace/:id` | produce lots, their journey stages, the QR image, scan count, publish/withdraw |
| Public verification | `/verify` and `/verify/<code>` | **no account, no sign-in** — the page a printed QR code opens |
| Offline Sync Centre | `/offline` | the queue of mutations captured without a connection and the result reported back for each one |
| Audit Log (admin) | `/admin/audit` | `IsAdminRole` only; counts and metadata over sensitive actions, never the private content behind them |

## The administrator control room

The Administrator workspace has five screens of its own under `/api/v1/admin/`, in addition to the
read-only monitoring and the `/django/admin/` links it has always had:

| Screen | Route | Reads | Writes |
|---|---|---|---|
| Users & roles | `/admin/users` | every account, its workspace grants, verification state and the counts of records it produced | account state (suspend / reinstate / deactivate), grant a workspace, revoke a workspace, assign an admin remit |
| Verification centre | `/admin/verifications` | grants awaiting a first decision, approved grants whose credential lapsed, and the evidence each account has already produced in that role | approve, reject or require recheck — always with a written reason and an optional expiry date |
| Marketplace management | `/admin/marketplace` | live listings, orders, equipment bookings and trade complaints | remove a listing, restore a listing, cancel an order, cancel a booking |
| Analytics & reports | `/admin/analytics` | registrations by workspace/region/language, farms and crop area per unit, marketplace volume, feature usage row counts, monthly trends, verification and support queues | none — CSV/PDF export is logged, not stored |
| AI & ML management | `/admin/ai` | the model artefacts on this server, their metadata and hashes, prediction and analysis records, assistant reply modes, languages in use | none |

Every one of those writes requires a reason in the request body, refuses the call without one, and
writes an `AuditEvent`. A page never renders an action the server would refuse: `GET /admin/me/`
returns the caller's remits and React hides the rest.

**Remits.** An administrator holds one or more of four remits, stored as Django `Group`s and
enforced by `adminpanel/permissions.py` on every endpoint — not by the React menu:

| Remit | Covers | Enforced today on |
|---|---|---|
| Super Admin | everything below, plus assigning remits and granting the Administrator workspace | every admin endpoint, and alone on `/admin/tiers/` and `/admin/users/{id}/tier/` |
| Operations Admin | accounts, verifications, listings, orders and bookings | `/admin/users/{id}/state/ roles/grant/ roles/revoke/`, `/admin/verifications/{grant_id}/decide/`, the marketplace writes |
| Content Admin | publishing and moderation screens | declared and reported by `/admin/me/`; no endpoint needs it yet, because the community/article moderation screens are the next module |
| AI System Admin | the AI health and model screens | declared and reported by `/admin/me/`; the AI endpoints are read-only, open to any administrator |

Remits are Django `Group` memberships named `AgriSathi admin / Operations Admin`, and an account
with an Administrator grant but no group is read as Operations, so a fresh install is never locked
out of its own panel. `python manage.py seed_roles` now records that Operations remit as a real
group for the demo `admin` account — deliberately not Super Admin, so the gate stays visible while
walking the panel: `/admin/users` opens and `/admin/tiers/` answers 403. A second remit is assigned
from **Users & roles → Remits** by someone who already holds Super Admin, or in Django admin under
*Groups*. A Django superuser holds all four.

An installation with no documents, no payment gateway, no AI key or no trained classifier says so on
these screens instead of showing invented numbers: the verification queue states that AgriSathi
stores no qualification documents and shows the account's own record instead, the marketplace page
states that money is not settled here, and the AI page reports a missing classifier as the honest
HTTP 503 fallback it is.

Copilot output is guidance, not a guaranteed prediction, and the page says so. Without
`OPENAI_API_KEY` the brief is still produced in full — every section is derived from database rows —
with `mode: "rules"`, no narrative paragraph, and a `reason` stating that no assistant key is
configured, rather than an empty screen or invented prose.

How it is wired:

- **Grants, not a single role column.** `accounts.UserRole` stores one approved/unapproved row per
  workspace (`user` + `role` is unique). `FarmerProfile.active_role` stores which workspace the
  account opens; `accounts.services.workspace_for()` ignores it if the grant has been revoked.
- **Registration is self-service only for five workspaces.** `POST /api/v1/auth/register/` accepts
  `role` of `farmer` (default), `buyer`, `equipment`, `transporter` or `warehouse`. Asking for
  `expert`, `cooperative`, `field_officer`, `support` or `admin` returns HTTP 400 — those are
  assigned by an existing administrator after verification — from the control room at
  `/admin/verifications` (approve, reject or require recheck, with a written reason) or in Django
  admin (`User` → *Role grants* inline, or `UserRole` → *Approve selected grants* / *Revoke selected
  grants*).
- **Every new account also gets the farmer workspace** (a post_save grant, plus a data migration that
  backfilled accounts created before roles existed). Revoke it from `/admin/users` or in Django admin
  if you want a pure buyer account — `core/tests_workspace.py` does exactly that to prove the gates
  are real.
- **Switching:** `POST /api/v1/auth/workspace/ {"role": "buyer"}`. The server re-checks the approved
  grant and answers `403 workspace_not_granted` for anything the account does not hold.
- **Where you land:** signing in opens the dashboard of your current workspace. Signing up as a farmer
  goes to the profile form first (village, state, language — the inputs the advisory features use);
  signing up as a buyer, provider, transporter or warehouse operator goes straight to that dashboard.
  A bookmarked dashboard you are not approved for shows a refusal page, and the API behind it answers
  403 regardless.

Enforcement is in `core/permissions.py` (`IsFarmer`, `IsBuyer`, `IsEquipmentProvider`,
`IsTransporter`, `IsWarehouseOperator`, `IsCooperativeManager`, `IsExpert`, `IsFieldOfficer`,
`IsSupportStaff`, `IsAdminRole`), applied per endpoint — reads that only return the caller's own rows
stay open, so a provider can still list the booking requests on their machines, a transporter the
trips booked on their vehicles, an operator the deposits at their sites and a farmer the tickets they
raised. Hiding the sidebar item in React is presentation only.

| Action | Requires |
|---|---|
| `POST /auth/password/change/`, `POST /auth/logout/`, `GET/POST /auth/account/deletion-request/`, `DELETE /auth/account/deletion-request/` | the signed-in account itself |
| `POST /auth/password-reset/`, `POST /auth/password-reset/confirm/` | **no account** — public, rate-limited (`auth` throttle) and enumeration-safe: the request endpoint says the same sentence whether or not the email exists |
| `GET/POST/PATCH/DELETE /delivery-addresses/`, `POST /delivery-addresses/{id}/make-default/` | own addresses only — the queryset is filtered to `user=request.user` and an id from another account is 404 |
| `POST/PATCH/DELETE /farms/ /crops/ /soil-tests/ /tasks/ /finance/transactions/ /irrigation/schedules/`, `/weather/*`, `/recommendations/*`, `/assistant/*`, `/disease-detection/*` | farmer |
| `GET/POST/PATCH/DELETE /irrigation/devices/`, `GET /irrigation/readings/`, `GET /irrigation/devices/{id}/readings/`, `POST /irrigation/devices/{id}/rotate-key/` | farmer, own devices only |
| `POST /irrigation/telemetry/` | **no user session** — the registered `device_id` plus its `X-Device-Key` header; unknown device and wrong key get the same 401 |
| `GET /twin/ /twin/farm/ /twin/plot/` | the **Farmer grant**; a `?farm=` or `?crop=` belonging to another account is 404 |
| `POST /marketplace/listings/` (browse and search stay public) | farmer |
| `POST /marketplace/inquiries/`, `POST /marketplace/reviews/` | buyer workspace. An inquiry is visible only to its buyer and seller; `…/reply/` is the seller's. A listing review needs the buyer's own **completed** order, one per order; `…/reply/` is the seller's. Reads of reviews are open to any signed-in account |
| `POST /equipment/bookings/` (approving/rejecting is the row's owner) | farmer |
| `POST /orders/` | buyer |
| `POST/PATCH/DELETE /equipment/` (listing machinery) | equipment provider |
| `GET /equipment/{id}/availability/` (public; optional `from=`/`to=` ISO dates) | none — returns only busy date windows, never who rented the machine; an incomplete, reversed or past window is 400 |
| `GET/POST/PATCH/DELETE /maintenance-records/`, `GET /maintenance-records/summary/` | equipment provider, own machines only |
| `POST /equipment-reviews/`, `POST /equipment-reviews/{id}/reply/` | a renter may review their own **completed** booking once; only the machine's owner may reply |
| `POST /consultations/` | farmer |
| `GET /experts/` | any signed-in account — only approved experts with an active account, searchable, never their email |
| `GET/PATCH /expert-profile/`, `GET/POST/PATCH/DELETE /expert-availability/` | approved expert; availability rows are private to their owner and overlapping windows are refused |
| `GET /consultations/queue/`, `POST /consultations/{id}/claim/`, `POST /consultations/{id}/respond/` | approved expert (or staff) |
| `POST/PATCH /learning/articles/` | approved expert, or Django staff |
| `POST/PATCH/DELETE /transport/vehicles/` (browsing vehicles is public) | transporter |
| `POST /transport/requests/` (accept/reject/start/deliver is the vehicle's owner; cancel is the raiser) | farmer, buyer or transporter |
| `POST/PATCH/DELETE /storage/facilities/` (browsing sites is public) | warehouse operator |
| `POST /storage/bookings/` (approve/reject/check-in/release is the site's owner) | any signed-in account |
| `POST/PATCH /cooperative/societies/`, `/cooperative/bulk-purchases/`, `/cooperative/bulk-sales/` | cooperative manager |
| `POST /cooperative/societies/{id}/join/`, `POST /cooperative/memberships/{id}/approve/` | the raiser; only their society's manager decides |
| `POST/PATCH/DELETE /field/visits/ /field/observations/ /field/follow-ups/` | field officer |
| `POST /support/tickets/` and its replies | any signed-in account (their own tickets) |
| `POST /support/tickets/{id}/assign/ /respond/ /resolve/ /close/`, internal notes | support staff |
| `POST/PATCH/DELETE /insurance/policies/ /insurance/claims/`, `POST /insurance/claims/{id}/documents/` (upload), `GET/DELETE /insurance/claim-documents/` (that viewset accepts GET and DELETE only), `GET /insurance/summary/` | farmer workspace, or a platform admin. For a non-admin the queryset is hard-filtered to `farmer=user`; a platform admin sees every claim **because an admin is the only person who can decide one** — a farmer cannot list another farm's claim by editing a URL, an id or a query string |
| `POST /insurance/claims/{id}/submit/ /withdraw/` (farmer), `…/request-review/ /settle/ /decline/ /close/` (administrator) | enforced in `insurance/services.py`, not in React: a farmer who POSTs `/settle/` gets 403 |
| `POST/PATCH/DELETE /traceability/batches/`, `…/{id}/publish/ /withdraw/ /events/ /qr/` | signed in; a farmer sees only their own lots, an admin reads and retires every lot |
| `GET /traceability/public/<code>/`, `GET /traceability/lookup/` | **no credentials at all** (`authentication_classes = []`) — an expired token cannot break a buyer's verification page |
| `POST/PATCH/DELETE /planning/plans/ /planning/harvest-entries/`, `…/compute/ /activate/ /close/ /refresh-risks/` | farmer workspace |
| `GET /copilot/brief/ /copilot/briefs/ /copilot/checklist/ /copilot/sources/`, `POST /copilot/briefs/`, `DELETE /copilot/briefs/{id}/` | **the Farmer grant** — `copilot/views.py` `farmer_gate` answers 403 `workspace_not_granted` for an account without it (`copilot/tests.py::test_non_farmer_get_brief_403`). `seed_roles` gives every demo account the Farmer grant alongside its own workspace, so `admin` holds it too; what it can build is only ever the caller's own rows, and a `?farm=` id the caller does not own is 404, so another farmer's farm existence is never confirmed |
| `POST /offline/batches/`, `GET /offline/pending/ /changes/ /summary/`, `POST /offline/batches/{id}/mutations/<cid>/result/` | any signed-in account, own queue only |
| `GET /audit/events/ /audit/summary/ /audit/actions/ /audit/admin-log/` | administrator only — and the serialisers expose counts and metadata, never a claim narrative, an uploaded document or a private conversation |
| `GET /consultations/all/`, `GET /platform/overview/`, `GET /dashboard/?role=admin` | administrator |
| `GET /admin/me/ /admin/options/ /admin/users/ /admin/users/{id}/ /admin/tiers/ /admin/verifications/pending/ /admin/verifications/history/ /admin/marketplace/summary/ listings/ orders/ bookings/ disputes/ /admin/analytics/overview/ /admin/ai/health/ /admin/ai/alerts/` | the Administrator workspace; reads are open to any remit |
| `POST /admin/users/{id}/state/ /admin/users/{id}/roles/grant/ /admin/users/{id}/roles/revoke/ /admin/users/{id}/tier/`, `POST /admin/verifications/{grant_id}/decide/`, `POST /admin/marketplace/listings/{id}/ /admin/marketplace/orders/{id}/cancel/ /admin/marketplace/bookings/{id}/cancel/`, `GET /admin/analytics/export/` | the same, **plus** the remit the action needs (`adminpanel/permissions.py`): accounts, verifications and the market need Operations or Super Admin, remits need Super Admin. Every one requires a `reason` in the body and writes an `AuditEvent`; a password hash, an API key and a buyer's message are not in any of these payloads |
| `GET /dashboard/?role=<x>` | only workspaces the caller holds |

Dashboards never invent numbers. `GET /api/v1/dashboard/` runs real aggregates over this
installation's SQLite rows and answers "no AI recommendation recorded yet" / a literal `0` when there
is nothing — including `GET /api/v1/platform/overview/` for administrators.

### The dashboard design system

The interface uses one "field ledger" visual language: deep evergreen application chrome, a warm
paper canvas, amber and lime signals, Bricolage Grotesque headings over Instrument Sans body text,
and large, softly rounded surfaces. The colours are CSS variables (`--canvas`, `--surface`,
`--ink`, `--line`, `--brand`, `--signal`, `--sidebar`, shadows and scrim) declared in
`frontend/src/styles/index.css` for light and re-declared under `.dark`; components use those
tokens, so new pages inherit both themes without a second palette. The ten workspace colour
families are still defined once in `frontend/tailwind.config.js` and mapped in
`frontend/src/layouts/theme.js`: forest (farmer), market (buyer), rig (provider), haul
(transporter), chill (warehouse operator), olive (cooperative), scholar (expert), earth (field
officer), relay (support) and command (administrator). `theme.js` returns **literal** class strings
for every role — Tailwind's JIT scanner can only keep utilities it can see written out, so nothing
here is ever built by interpolation.

The pieces, in `frontend/src/styles/index.css`:

| Primitive | What it gives you |
|---|---|
| `.app-sidebar` / `.app-header` | deep evergreen navigation and a frosted sticky header, with the shared `.side-link` active pill |
| `.workspace-switcher` / `.workspace-menu` | the header dashboard pull-down: only approved workspaces, current item checked, and a mobile layout that stays inside the viewport |
| `.dash-hero` | gradient identity band with a painted field pattern, a workspace glyph (hidden on small screens to keep copy legible), and the "counted live from …" line |
| `.card` / `.tile` / `.mini-stat` | surfaces, metric cards with an icon tile and bottom accent rule, and paired label/value blocks |
| `.auth-shell` / `.auth-panel` / `.role-select` | the split sign-in, reset and registration layout, including the five-role self-service dropdown (a bottom sheet on phones) |
| `.landing-*` | the public landing page: dark editorial hero, capability orbit, module and workspace grids, and closing call to action |
| `.table-wrap` / `.th` / `.td` | crisp data tables that keep their borders and text readable in dark mode |
| `.modal-backdrop` / `.modal-panel` | centred dialogs with a scrim, rounded panel and fixed header/footer |
| `.focus-row` | the list rows under a metric grid, with the accent bar from the workspace colour |
| `.rise` | staggered entrance (`--d` delay per tile), disabled under `prefers-reduced-motion` |
| print rules | dashboards print with their colours intact and no hover lift |

Loading renders tile skeletons, an API failure renders a retryable error state, and an empty list
says what to do next — there is no placeholder number anywhere. Screenshots of the finished light,
dark and mobile states are in `docs/screenshots/redesign/`.

**Appearance, language and workspace switching.** The header carries the workspace pull-down, a
light/dark/system switch and a language menu (English, हिन्दी, ગુજરાતી, मराठी). The same language
menu also sits in the top bar of the four screens *before* sign-in — sign in, registration, forgot
password and reset password — so a browser left in another language is never stranded on a
half-translated form with no way back to English. The pull-down is a
real menu (`aria-haspopup`, `menuitemradio`, Escape/outside-click close); it lists only workspaces
Django has approved, and the switch request is re-checked server-side, so the menu is a convenience
rather than the permission boundary. Registration uses the same menu language for its five
self-service workspaces — a drop-down on desktop, a bottom sheet on phones, with arrow-key and
Escape support — instead of a grid of role cards. A theme switch applies immediately and, when set to *system*,
follows the OS preference live. Both choices are mirrored to the account (`theme_preference`,
`preferred_language`) through `PATCH /auth/profile/`, so they follow the person to another browser;
a signed-out visitor's choice stays in that browser and the Settings page says `local-only` rather
than pretending it was stored server-side. A tiny inline script applies the saved theme before
React mounts, so a dark-theme reload never flashes white. UI strings are translated from the
visible English source text via `frontend/src/i18n/glossary.js`; a string with no entry falls back
to English rather than showing a message key. Voice input/output on the assistant and advisory
pages uses the same language setting where the browser exposes the Web Speech API, and the UI says
so when it does not.

Try it without creating anything: sign in as `demo`, `buyer`, `trans`, `storage`, `fpo`, `officer`,
`support`, `expert` or `admin` (all `DemoPass!234`) after
`python manage.py seed_demo && python manage.py seed_roles --with-queue --with-network`. `demo` also
holds the equipment provider workspace, so the switcher shows two entries for that account. The
database shipped in this archive already has that seed applied, plus the transport trip, storage
deposit, cooperative membership and bulk trades `--with-network` writes through the same service
functions the API uses — so every dashboard has real rows on first load. The same flag adds the
field officer's completed visit, crop observation, open follow-up and next appointment, and a
support ticket that is already resolved (with a staff reply and an internal note) beside one left
open and unclaimed. `--with-queue` adds two
**unclaimed** farmer consultations, which is how you see the expert *Claim* button.

## 6. Training the models

```powershell
cd C:\path\to\AgriSathi\backend
.\.venv\Scripts\Activate.ps1

# Crop recommender (scikit-learn RandomForest, ~20 seconds)
python manage.py train_crop_model

# Plant-disease classifier (PyTorch, frozen MobileNetV3-Small backbone + linear head).
# PyTorch/torchvision are optional extras and are NOT in requirements.txt:
python -m pip install torch torchvision
python manage.py train_disease_model --dataset <train-folder> --test-dataset <test-folder> `
    --framework torch --force
```

- **Crop dataset**: `backend/ai_engine/crop_recommendation/data/Crop_recommendation.csv` — the public
  Kaggle "Crop Recommendation" dataset (2200 lab soil/climate readings, 22 crops, standard crop
  names). Read `backend/ai_engine/crop_recommendation/DATASET.md` for provenance, the per-crop ranges,
  and the licence note. It is **not** field-measured data for any one region; do not present it as local
  field data. `--regenerate-dataset` still writes the documented synthetic generator's CSV to
  `data/crops.csv` if you want the older opt-in fallback.
- **Crop artifacts**: `backend/ai_engine/crop_recommendation/artifacts/crop_model.joblib`,
  `label_encoder.joblib`, `model_meta.json`. Paths are resolved from the project root, so the
  commands work from any working directory. `model_meta.json` records the exact `model_version`,
  dataset file and provenance string that produced the deployed model.
- **Disease dataset**: the public PlantVillage leaf archive (38 classes; the four
  `Corn_(maize)___*` folders are aliased to the catalog `Corn___*` ids by
  `ai_engine/disease_detection/labels.py`). Point `--dataset` at a folder with one sub-folder per
  class and `--test-dataset` at the archive's official held-out folder. The trainer writes
  `disease_model.pt` (TorchScript, ImageNet normalisation baked in) plus a
  `disease_model_meta.json` model card holding the ordered label list.
- **Disease artifacts**: `backend/ai_engine/disease_detection/artifacts/disease_model.pt` and
  `disease_model_meta.json`. `.joblib` and `.h5` artifacts are still accepted (selection order
  `.pt` → `.joblib` → `.h5`). Until an artifact exists the endpoint returns HTTP 503 with an honest
  "no model installed" message — see `backend/ai_engine/disease_detection/install_model.md`.
- **Verify**: `python manage.py doctor_disease_model --check` and
  `python manage.py doctor_disease_model --sample path\to\leaf.jpg`.

## 7. Optional integrations

| Feature | Needs | Without it |
|---|---|---|
| AI assistant | `OPENAI_API_KEY` (+ `OPENAI_MODEL`) | Labelled offline knowledge-base answers, marked `mode: fallback` |
| AI Farm Copilot | `OPENAI_API_KEY` for the optional summary paragraph | The identical brief, with `mode: "rules"` and a `reason` explaining that no narrative model is configured — every section is derived from database rows either way |
| Crop recommendation | trained model artifacts | HTTP 503 telling you to run `train_crop_model` |
| Disease detection | a trained image classifier | HTTP 503 "no model installed", never a random guess |
| Weather | none by default (open-meteo) | Set `WEATHER_PROVIDER=openweathermap` + `WEATHER_API_KEY` if preferred |
| Mandi prices | `MARKET_DATA_API_KEY` | Clearly labelled seeded sample prices |
| Password-reset email | an SMTP account (`EMAIL_BACKEND` + `EMAIL_HOST`/`EMAIL_PORT`/`EMAIL_HOST_USER`/`EMAIL_HOST_PASSWORD`/`EMAIL_USE_TLS`) | The console backend prints the reset link in the runserver window; every other account feature works unchanged |
| Sensor devices | no external key — the account registers a device and copies the one-time key | The key is shown once and stored as a hash. A device marked **simulated** has its readings labelled `simulated`, never presented as field measurements |

See `docs/INTEGRATIONS.md`. **API keys live only in `backend/.env`** and are never shipped to the browser.

## 8. Running the tests

```powershell
cd C:\path\to\AgriSathi\backend
.\.venv\Scripts\Activate.ps1
python manage.py test            # full Django suite (includes core/tests_workspace.py)

python manage.py test accounts farms crops      # one module group
python manage.py test core.tests_workspace      # the workspace permission matrix only
python manage.py test insurance traceability planning copilot offline audit
python manage.py test action_planner             # the planner rules, transitions and API (77 tests)
```

```powershell
cd C:\path\to\AgriSathi\frontend
npm test                         # 205 vitest tests across 12 files — no Django server needed
npm run test:watch               # the same suite, re-run on save
npm run build                    # production build must succeed
```

`npm test` runs [vitest](https://vitest.dev) with jsdom and Testing Library. The suite covers the
transport layer (`src/services/api.pipeline.test.js` — Bearer attachment, the single-flight 401
refresh, the offline queue), the shared hooks and UI chrome (`src/hooks`, `src/components/ui.test.jsx`),
the route gates (`src/routes/protectedRoute.test.jsx`), the sign-in/registration/recovery screens
(`src/pages/auth.test.jsx`), and the language switcher (`src/i18n/language.test.jsx`). It drives real
submits against a mocked `src/services/auth`; the providers, i18n and router stay real.
`src/test/render.jsx` is the one helper every component test uses — read its comments before writing
a new test, in particular the two traps it records (mock overrides go *after* rendering, and `rerender`
drops the wrapper so render twice instead).

Last run on the machine that built this archive (Python 3.14.6, Node 24): `python manage.py test`
executed **1377 tests — OK in 389.6s** (`--parallel 4`), `manage.py check` reported no issues,
`manage.py check --deploy` reported only the deliberate HSTS-preload advisory, `npm test` reported
**205 passed (205) in 12 files in 4.85s**, and `npm run build` compiled every routed page
successfully in 10.08s. `docs/FEATURE_STATUS.md` §10
lists every command that was executed for this delivery and what each one returned.
`crop_model.joblib` was retrained from the shipped dataset before packaging; its own
`model_meta.json` records 2200 rows, 22 crops and accuracy 0.993 on a 440-row held-out split —
see `docs/ai-model-card.md` for what that number does and does not mean (it measures the Kaggle
dataset, not a Gujarat field).

## 9. Using the API directly

```powershell
# register (role is optional: farmer | buyer | equipment | transporter | warehouse; expert,
# cooperative, field_officer, support and admin are assigned by an
# administrator from /admin/verifications (or in Django admin), and asking for them here returns 400)
curl -X POST http://127.0.0.1:8000/api/v1/auth/register/ `
  -H "Content-Type: application/json" `
  -d '{"username":"rama","email":"rama@example.com","password":"StrongPass!234","password_confirm":"StrongPass!234","role":"buyer"}'

# login (returns access + refresh tokens and the user object, including roles and workspace)
curl -X POST http://127.0.0.1:8000/api/v1/auth/login/ `
  -H "Content-Type: application/json" `
  -d '{"username":"rama","password":"StrongPass!234"}'

# change password (proves the current one; every refresh token is revoked)
curl -X POST http://127.0.0.1:8000/api/v1/auth/password/change/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"current_password":"StrongPass!234","new_password":"EvenStronger!567","new_password_confirm":"EvenStronger!567"}'

# password reset. With the default console email backend the link prints in the runserver window.
curl -X POST http://127.0.0.1:8000/api/v1/auth/password-reset/ `
  -H "Content-Type: application/json" -d '{"email":"rama@example.com"}'
curl -X POST http://127.0.0.1:8000/api/v1/auth/password-reset/confirm/ `
  -H "Content-Type: application/json" `
  -d '{"uid":"<uid-from-link>","token":"<token-from-link>","new_password":"FreshPass!890","new_password_confirm":"FreshPass!890"}'

# logout blacklists the refresh token it is given (a garbage token is tolerated)
curl -X POST http://127.0.0.1:8000/api/v1/auth/logout/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"refresh":"<REFRESH_TOKEN>"}'

# account closure: a request with a typed confirmation, not an instant delete.
# DELETE the same URL to withdraw a pending request.
curl -X POST http://127.0.0.1:8000/api/v1/auth/account/deletion-request/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"password":"StrongPass!234","reason":"Moving abroad","confirmation":"DELETE"}'

# move to another workspace this account holds (403 workspace_not_granted otherwise)
curl -X POST http://127.0.0.1:8000/api/v1/auth/workspace/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"role":"buyer"}'

# the numbers behind the dashboard for that workspace
curl http://127.0.0.1:8000/api/v1/dashboard/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# create a farm
curl -X POST http://127.0.0.1:8000/api/v1/farms/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"name":"Riverfield","location":"Anand, Gujarat","area":"4.5","area_unit":"acre","soil_type":"loamy","irrigation_method":"borewell"}'

# register a sensor device (the response carries api_key exactly once; only its hash is stored)
curl -X POST http://127.0.0.1:8000/api/v1/irrigation/devices/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"farm":1,"name":"North block probe","device_id":"AGR-001","mode":"real","active":true}'

# what the hardware sends: no user session, just the device id and its key
curl -X POST http://127.0.0.1:8000/api/v1/irrigation/telemetry/ `
  -H "X-Device-Key: <DEVICE_KEY>" -H "Content-Type: application/json" `
  -d '{"device_id":"AGR-001","soil_moisture":31.5,"temperature":27.2,"humidity":64,"pump_status":"off"}'

# the read-only digital twin for one farm (?farm= and ?crop= optional on the plot call)
curl "http://127.0.0.1:8000/api/v1/twin/farm/?farm=1" -H "Authorization: Bearer <ACCESS_TOKEN>"
curl "http://127.0.0.1:8000/api/v1/twin/plot/?farm=1&crop=1" -H "Authorization: Bearer <ACCESS_TOKEN>"

# crop recommendation (soil values are kg/ha; rainfall in mm)
curl -X POST http://127.0.0.1:8000/api/v1/recommendations/predict/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"N":90,"P":42,"K":43,"temperature":24.5,"humidity":80,"ph":7,"rainfall":110,"top_n":3}'

# ask the assistant (falls back to the offline knowledge base without an AI key)
curl -X POST http://127.0.0.1:8000/api/v1/assistant/chat/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"message":"how do I improve soil organic matter","farm_context":true}'

# save a delivery address (the first one becomes the default automatically)
curl -X POST http://127.0.0.1:8000/api/v1/delivery-addresses/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"label":"Home","recipient_name":"Rama Patel","phone":"9876543210","line1":"12 River Road","city":"Anand","state":"Gujarat","pincode":"388001","is_default":true}'

# ask a seller a question (Buyer workspace); only the two participants can read the thread
curl -X POST http://127.0.0.1:8000/api/v1/marketplace/inquiries/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"listing":1,"message":"Is this lot graded A, and when was it harvested?"}'
# the seller answers: POST /api/v1/marketplace/inquiries/1/reply/ {"reply":"..."}

# review a completed order (Buyer workspace, one review per order)
curl -X POST http://127.0.0.1:8000/api/v1/marketplace/reviews/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"order":1,"rating":5,"comment":"Grain arrived dry and as described."}'

# public busy windows (no token) and a real availability check for one machine
curl "http://127.0.0.1:8000/api/v1/equipment/1/availability/?from=2026-11-01&to=2026-11-03"

# service history for the provider's own machine; summary returns counts and total cost
curl -X POST http://127.0.0.1:8000/api/v1/maintenance-records/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"equipment":1,"performed_on":"2026-10-20","description":"Replaced oil filter and hydraulic hose","cost":"1200","completed":true}'
curl "http://127.0.0.1:8000/api/v1/maintenance-records/summary/" -H "Authorization: Bearer <ACCESS_TOKEN>"

# verified experts open to requests, then an approved expert's own profile and weekly window
curl "http://127.0.0.1:8000/api/v1/experts/?available=1&search=soil" -H "Authorization: Bearer <ACCESS_TOKEN>"
curl -X PATCH http://127.0.0.1:8000/api/v1/expert-profile/ `
  -H "Authorization: Bearer <EXPERT_TOKEN>" -H "Content-Type: application/json" `
  -d '{"headline":"Soil health and cotton agronomy","is_accepting_requests":true,"max_open_requests":5}'
curl -X POST http://127.0.0.1:8000/api/v1/expert-availability/ `
  -H "Authorization: Bearer <EXPERT_TOKEN>" -H "Content-Type: application/json" `
  -d '{"weekday":0,"start_time":"09:00","end_time":"12:00","is_active":true}'

# ---- wave 3: protect, plan, prove ----

# the copilot brief for one farm on one date (farmer workspace only; ?farm= and ?date= optional)
curl "http://127.0.0.1:8000/api/v1/copilot/brief/" -H "Authorization: Bearer <ACCESS_TOKEN>"

# ---- AI Farm Action Planner ----

# read the plan without writing anything (?farm= and ?crop= optional; farmer grant required)
curl "http://127.0.0.1:8000/api/v1/planner/plan/" -H "Authorization: Bearer <ACCESS_TOKEN>"

# re-read this account's records and store the resulting suggestions (idempotent per rule+farm+crop)
curl -X POST "http://127.0.0.1:8000/api/v1/planner/generate/" `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" -d '{}'

# accept action 1: creates a real FarmTask (body: {"due_date":"2026-10-28","note":"optional"})
curl -X POST http://127.0.0.1:8000/api/v1/planner/actions/1/accept/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"due_date":"2026-10-28"}'
# other transitions: /schedule/ {"due_date":…}, /dismiss/ {"reason":…} (reason required),
# /reopen/, /outcome/ {"outcome":"improved","note":"…"} (only once the task is completed)

# transparency: which tables were read, how many rows, and as of when
curl http://127.0.0.1:8000/api/v1/planner/sources/ -H "Authorization: Bearer <ACCESS_TOKEN>"
# how the suggestions have landed: decisions, completed tasks and recorded outcomes
curl http://127.0.0.1:8000/api/v1/planner/outcomes/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# insurance cover + claim queue for this farmer
curl http://127.0.0.1:8000/api/v1/insurance/summary/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# raise a claim, then submit it. Only an administrator can settle/decline/close it afterwards.
curl -X POST http://127.0.0.1:8000/api/v1/insurance/claims/ `
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" `
  -d '{"policy":1,"loss_type":"flood","event_date":"2026-09-14","affected_area":"1.5","description":"Standing water after three days of continuous rain","estimated_loss":"18500"}'
curl -X POST http://127.0.0.1:8000/api/v1/insurance/claims/1/submit/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# yield projection + live risk flags for a season plan
curl http://127.0.0.1:8000/api/v1/planning/overview/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# the farmer's own trace lots, then publish one and read the PNG/SVG the label prints
curl http://127.0.0.1:8000/api/v1/traceability/batches/ -H "Authorization: Bearer <ACCESS_TOKEN>"
curl -X POST http://127.0.0.1:8000/api/v1/traceability/batches/1/publish/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# verification: no token, no session — this is what the printed QR code opens
curl http://127.0.0.1:8000/api/v1/traceability/public/AGT-XXXXXXXXXX/

# what the device queued while offline, and what the server did with each mutation
curl http://127.0.0.1:8000/api/v1/offline/summary/ -H "Authorization: Bearer <ACCESS_TOKEN>"

# audit trail — administrator only, and aggregate metadata only
curl http://127.0.0.1:8000/api/v1/audit/summary/ -H "Authorization: Bearer <ADMIN_TOKEN>"
```

Every endpoint is under `/api/v1/`. Full list: `docs/FEATURE_MAP.md`.

## 10. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `no such table: ...` | Migrations not applied: `python manage.py migrate` |
| Login works in API but page shows "Cannot reach server" | Backend not running, or wrong `VITE_API_BASE_URL`; restart `npm run dev` after editing `.env` |
| CORS error in the browser console | Add your frontend origin to `FRONTEND_URL` in `backend/.env` |
| `404` on every page after refresh | You opened `dist/` without a server — use `npm run preview` or `npm run dev` |
| "Cannot reach the AgriSathi server" on the website | The backend process is not running. Run `python manage.py runserver 8000` again, or double-click `Run-AgriSathi.bat` |
| After signing in, every page reports not authenticated (or the log shows `500` on `auth/token/refresh/`) | The browser kept a token from **another copy** of this project or another database. Open DevTools and run `localStorage.clear()`, then sign in again. Per-install secret keys now make such a token fail cleanly with 401 instead of 500 |
| The website suddenly stops responding, no error | You clicked inside the Command Prompt window. Windows **pauses** a running console program when it enters text-selection mode; press `Enter` or `Esc` in that window, or untick QuickEdit Mode in its Properties |
| You opened `http://127.0.0.1:8000/` and it isn't the app | Correct — that is the API port. It now shows a signpost page linking to **http://localhost:5173** |
| `403 … workspace is not enabled on your account` | The account has no approved grant for that action. Grant it from `/admin/users` (or Django admin: `User` → *Role grants*) and sign in again — this is the permission layer working, not a bug |
| A dashboard shows the wrong role after login | `FarmerProfile.active_role` is a saved server-side choice. Use the workspace menu at the top of the header; only granted workspaces are listed |
| Crop page says model not trained | Run `python manage.py train_crop_model` |
| Disease page says classifier missing | Expected until you install a model — see `ai_engine/disease_detection/install_model.md` |
| Password-reset email never arrives | With the default console backend it is not sent — read the runserver window. For real mail set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and the `EMAIL_*` values, then restart the server |
| A reset link says it is invalid or expired | Links last `PASSWORD_RESET_TIMEOUT` seconds (one hour by default) and stop working after a successful use. Request a new one |
| Device telemetry answers `401 invalid_device_credentials` | The `device_id` and `X-Device-Key` header must match an **active** registered device; the key is shown only once, so rotate it in Irrigation → Devices if it was lost. A wrong key and an unknown device deliberately give the same answer |
| The theme or language resets on another browser | Both are saved in `FarmerProfile` (`theme_preference`, `preferred_language`) and follow the account. A change made while signed out stays local until the next sign-in |
| Sign-in and registration show some labels in another language | That browser stored an interface language in `localStorage` (`agrisathi.ui-language`) and it applies before sign-in. Use the **Interface language** menu in the top bar of those screens and pick English — it applies immediately, no reload. Mixed wording is the other half of the same design: a label the glossary has not been given a reviewed translation for deliberately stays in English instead of showing a guess |
| `Pillow`/`reportlab` install fails | Use the pinned `requirements.txt` and an activated venv |
| Port 8000 busy | `python manage.py runserver 8001` and update `VITE_API_BASE_URL` |
| `/admin/users` answers `404` on every admin screen, or the sidebar shows a control room that will not load | Port 8000 is held by an **older copy** of AgriSathi (a second checkout, or a window from a previous run), and an older copy has no `adminpanel` routes. Find it with `netstat -ano \| findstr :8000`, then close that Command Prompt window or `taskkill /PID <pid> /F` before running `Run-AgriSathi.bat` again. The sign of the right server: `http://127.0.0.1:8000/api/v1/admin/users/` returns `401`, not `404` |

## 11. Security notes

- Passwords hashed by Django; registration validates strength server-side.
- **JWT signing is per install.** If `DJANGO_SECRET_KEY` is unset (or still the placeholder),
  `config/settings.py` generates a random key once and stores it in `backend/.secret_key`, which is
  gitignored. Two checkouts of this project therefore cannot accept each other's login tokens —
  with one shared dev key, a token minted by copy A used to half-work against copy B and surface as
  a confusing 401/500. Set a real `DJANGO_SECRET_KEY` in `.env` for production.
- All private records are scoped to `request.user` in the queryset **and** checked with object-level
  permissions (`core.permissions.IsOwner`) — the frontend is never the only gate.
- **Workspaces are checked on the server.** `POST /auth/workspace/` and `GET /dashboard/?role=` both
  re-read the caller's approved `UserRole` grants, so editing the URL, the request body or
  `localStorage` cannot open another role's data; `core/tests_workspace.py` asserts 403 for each of
  those attempts.
- Uploads are validated for type and size, stored under `backend/media/`, which is gitignored.
- **Access control is logged, and only an administrator can read that log.** `audit` writes one
  append-only row for each event a person should be able to account for later: sign-in, failed
  sign-in, sign-out, account creation, workspace switch, workspace *refusal*, and a role grant or
  revoke (`AuditEvent.Action`, written from `accounts/views.py` and `accounts/services.py`). Names
  are stored as they were at the time, so the trail still reads correctly after an account is
  renamed or deleted. `record()` deliberately never raises — a security trail must be able to break
  a login flow. The request origin is kept only as a truncated salted hash (`origin_hash`), and that
  hash is not serialised: an administrator can tell that two events came from the same place, and
  that is all. `GET /api/v1/audit/events/ /summary/ /actions/ /admin-log/` are all `IsAdminRole`,
  and the Django admin surface for `AuditEvent` is read-only.
- **Destructive and irreversible moves need a reason typed by a human, and a legal transition.**
  `insurance.services` refuses to decline a claim without a note explaining why, and refuses to
  settle one without an amount greater than zero (it is copied from the insurer's letter — AgriSathi
  never computes a payout). Both `insurance` and `traceability` keep an explicit status graph
  (`draft → published → withdrawn → published`; a claim's five states likewise), taken under
  `select_for_update()` inside `transaction.atomic()`, so a row cannot be jumped into a state its
  current one does not allow. Withdrawing a lot stops the printed code resolving immediately;
  re-publishing it is a separate, explicitly-acted-upon move. Each decision writes its own
  `ClaimEvent` / journey row, so it stays attributable afterwards.
- **The public verification page is the only credential-free surface, and it is field-limited.**
  `traceability/urls.py` registers `PublicBatchView` with `authentication_classes = []` so a buyer
  holding an expired token still gets the same answer as a stranger; the response is a
  hand-written allow-list (`public_code`, crop, variety, harvest date, grade, a quantity band, the
  display name the farmer chose, the journey, plus a village line and a contact line only when the
  farmer ticked the matching checkbox). No phone, email, exact address, coordinate, money figure or
  internal id is reachable through it, and a dead code returns one indistinguishable 404 sentence.
- **No AI key ever reaches the browser.** `copilot`, `assistant` and the recommendation models read
  `OPENAI_API_KEY` from `backend/.env` on the server; the frontend bundle contains no key and the
  brief payload only reports the model *label*.
- Errors return a consistent `{success:false, error:{code,message,errors}}` shape without tracebacks.
- Money uses `DecimalField`; orders, bookings and stock updates run inside `transaction.atomic()`.
- Rate limiting is configured for anonymous, authenticated and chat endpoints.
- **Ending a session is server-enforced.** `POST /auth/password/change/` and a completed password
  reset both call `revoke_all_tokens()`: every outstanding refresh token is blacklisted, so the old
  password's sessions cannot be renewed. `POST /auth/logout/` blacklists the refresh token supplied
  in the body (an expired or already-blacklisted token is tolerated), and a deletion request does
  the same. The access token already in the browser remains valid only until its short lifetime
  expires.
- **Password reset never confirms that an email exists.** `POST /auth/password-reset/` answers one
  sentence for a known address, an unknown address and a closed account alike, is rate-limited by
  the `auth` throttle, and logs an SMTP failure rather than turning it into an account oracle. The
  link uses Django's token generator, expires after `PASSWORD_RESET_TIMEOUT` (one hour) and stops
  working once used. SMTP credentials live in `backend/.env` and are never sent to the browser.
- **Account closure is a request, not an immediate delete.** A signed-in account must prove its
  password and type `DELETE`; the request revokes its tokens and marks
  `FarmerProfile.account_state = deletion_requested`, but an administrator reviews it in the
  control room. That keeps financial records, claims and the audit trail intact. The owner can read
  the pending request and `DELETE /auth/account/deletion-request/` to withdraw it.
- **Sensor device keys are bearer credentials stored as Django password hashes.** The plaintext key
  is returned exactly once on registration or rotation and is never serialised afterwards. The
  telemetry endpoint (`POST /irrigation/telemetry/`) deliberately removes JWT authentication and
  accepts only `device_id` + `X-Device-Key`, compares the key with `check_password`, and gives an
  unknown device and a wrong key the same 401. Readings are labelled `device` or `simulated` from
  the device's registered mode, so a test feed is never presented as a field measurement. The
  endpoint accepts measurements only — there is no pump command channel.
- **Addresses, inquiries and reviews are row-scoped.** Delivery addresses are filtered to
  `user=request.user`; an inquiry is visible only to its buyer and seller; a listing or equipment
  review can only be created by the renter from their own completed order/booking, once, and its
  reply only by the seller/owner. Object-level checks run in the view or serializer, so editing an
  id in the URL cannot reveal another account's rows.

## 12. Limitations and production considerations

SQLite is single-writer — for real deployments move to PostgreSQL and set `DJANGO_DEBUG=false`,
a real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, a static file server (`collectstatic`), HTTPS,
and a WSGI/ASGI server such as Waitress or Gunicorn behind a reverse proxy. `ALLOWED_HOSTS`, CSRF and
CORS are environment-driven. The marketplace connects farmers directly; **no payment is processed by
AgriSathi** — order records are not receipts. Crop and disease advice should be confirmed locally.

A few more things worth stating plainly:

- **The digital twin is a schematic, not a map.** AgriSathi stores no land survey, no GPS boundary,
  no satellite imagery and no live field-sensor feed. A tile's area is the crop area the farmer
  recorded; its growth stage is arithmetic on the sowing and expected-harvest dates the farmer
  typed; its health flags quote saved prediction and observation rows matched by crop name. A plot
  with no recorded area is drawn as a labelled placeholder, stale weather is reported as stale, and
  the API's `limitations` list is rendered on the page rather than hidden.
- **A sensor device is authenticated, not attested, and it cannot control anything.** The device
  key proves possession of a credential; it does not prove the hardware is calibrated, installed at
  the farm or measuring real soil. Values are range-checked (moisture 0–100, temperature −20–60,
  humidity 0–100) but not verified. There is no command channel back to the device, and a device
  registered in `simulated` mode has every reading labelled `simulated`. Irrigation advice remains
  guidance, not a pump instruction.
- **Password-reset email is console-only until you configure SMTP.** The default backend prints the
  reset link in the runserver window, which is fine for a local demo and wrong for production: on a
  shared server that window is a credential. Set the `EMAIL_*` variables for a real deployment.
- **Administrator actions are recorded, and only an administrator can read that record.** The
  control room (`/admin/users`, `/admin/verifications`, `/admin/marketplace`, `/admin/analytics`,
  `/admin/ai`) does the routine platform work: state an account, grant or revoke a workspace, decide
  a verification, remove or restore a listing, cancel an order or a booking, export a report. Each
  of those needs a written reason and writes an `AuditEvent`; bulk editing rows that are not on that
  list still happens in `/django/admin/`, where grants, schemes and articles are edited directly.
  Which dashboard a browser may open comes from the approved `roles` list and the current
  `workspace` returned by `/api/v1/auth/me/` — no page acts on the `is_staff` flag in that payload,
  and every request is re-checked against the grant server-side. Experts get a real moderation
  surface for their own queue (`claim` / `respond`), farmers do not get staff tools, and no page
  pretends to be a moderation console it cannot be.
- **Weather alerts are model-derived advisories.** `generate_weather_alerts` evaluates the cached
  open-meteo forecast rows against fixed thresholds (it makes no network call, so it is cron-safe);
  they are not official IMD warnings and the API says so in every payload.
- **A trace code proves nothing by itself.** It links a buyer to the records *this farmer typed into
  AgriSathi* — nobody inspects, tests or certifies a lot, and `/verify/<code>` prints that sentence
  above the results. Withdrawal is honoured immediately (the code stops resolving), and quantity is
  published as a band rather than an exact figure.
- **Yield projections are arithmetic over your own rows, not a forecast.** With enough comparable
  harvest history the low/high band is the min/max of *your* recorded ratios; without it, the band is
  a fixed −20%/+20% around the assumed yield and is labelled `assumed-inputs` with
  `confidence: "low"` and a stated reason. Nothing in `planning` is a trained model, no plan is
  described as guaranteed, and `compare_plan_vs_actual` returns `null` variance with a reason until a
  real harvest entry exists.
- **Offline mode is a ledger, not a database replica.** The device registers the mutations it
  captured while it had no signal, AgriSathi stores each one as its own row, and the result of a
  mutation is *reported back* per mutation (`POST /offline/batches/{id}/mutations/<client_mutation_id>/result/`)
  by the app when the connection returns. Batch status and the applied/failed counts are derived
  only from the rows that were genuinely recorded — a queued write that failed off-grid stays
  visible as a failure in the Sync Centre instead of being rounded up into a clean batch.
  `client_batch_id` and `client_mutation_id` are unique **per user**, so a replayed registration
  cannot double-apply; one farmer recording a result onto another's mutation raises `LookupFailed`
  and answers 404, never a 403 that would confirm the row exists. The change feed is strictly
  read-only, capped at 200 rows, reports deletions by comparing id sets, and never echoes a stored
  payload back to a client.

## 13. The document set to hand to a department

Fourteen files in `docs/`, each written from the code rather than from intention. Read them in
this order if you are assessing the project; read the first two if you only have ten minutes.

| Document | What it answers | Honest caveat |
|---|---|---|
| `FEATURE_STATUS.md` | What exists, labelled A/B/C/D with the evidence behind each label | the B rows are the interesting ones |
| `FEATURE_MAP.md` | Feature → Django app → endpoint → React page → service module | reference, not assessment |
| `architecture.md` | How the system is shaped and where each responsibility lives | describes today, not the target |
| `database-schema.md` | All 70 models and 919 fields, generated from the registry | regenerate after any model change |
| `api-documentation.md` | Conventions, the 44 endpoint groups, worked device examples | live spec is `/api/v1/docs/` |
| `security-plan.md` | What is enforced in code today + the prioritised remediation list | §9 lists what is **not** done |
| `privacy-plan.md` | Personal data collected, who can read it, farmer rights, proposed retention | no consent capture yet; retention unenforced |
| `ai-model-card.md` | Training data, measured metrics, failure modes, what the numbers do not prove | metrics are dataset-specific, not field accuracy |
| `deployment-guide.md` | Settings, gunicorn + nginx, backups, the pre-launch checklist | nothing is deployed yet |
| `pilot-plan.md` | How to test with real users, the metrics, and the stop conditions | a plan, not a result |
| `user-manual-en.md` / `user-manual-gu.md` | A farmer's manual in English and ગુજરાતી | Gujarati is a translation of the same screens |
| `INTEGRATIONS.md` | Which features need a key or a trained model, and what they do without one | no government API is connected |
| `EXISTING_PROJECT_AUDIT.md` | The earlier audit; kept for the record | superseded on status questions by `FEATURE_STATUS.md` |

Plus `hardware/` (firmware, wire protocol, simulator, wiring/calibration/safety/BOM) and the one
sentence that should appear in any submission: **the application layer is tested; the weather,
model, hardware, email, backup and government-data paths are documented rather than proven.**
