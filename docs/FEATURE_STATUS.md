# AgriSathi — feature status report

An honest inventory of this build. Every capability the project proposal or the master plan
names gets one of four labels, plus the specific evidence that earned it. Nothing here is a
claim about a government approval, a live integration, or a field result.

| Label | Meaning | Bar to clear |
|---|---|---|
| **A — Implemented and tested** | Code runs, and an automated test in this build asserts the behaviour from request to persisted row | a `def test_` that would fail if the feature broke |
| **B — Implemented but unverified** | Code runs, but the real-world dependency or the end-to-end path has never been exercised in this build: a live external call, a model file, a browser-only API, firmware on silicon | one documented run against the real thing |
| **C — In progress** | The data and most of the path exist, but a named part of the user-visible promise is missing | finish the named part |
| **D — Planned** | No code. Design intent only | build it |

**Evidence sources used to fill this in:** the Django test suite (1,377 test methods across
37 apps — the per-app counts are in §9), the generated OpenAPI document (281 paths, 411
operations, 0 generation errors), the model registry (70 models, 919 fields, 58 migrations
in 34 apps), `frontend/src/App.jsx` (84 routes, 95 JSX files), and reading the actual view,
serializer and artifact files. Where a claim rests on something that has never been run from
this machine, it is labelled B and says so.

---

## 1. Accounts, roles and sessions

| Capability | Status | Evidence |
|---|---|---|
| Register, log in, refresh, log out | **A** | `accounts` (22 tests); SimpleJWT with rotating refresh tokens; `POST auth/logout/` blacklists the supplied refresh token |
| Ten workspaces on one account, switched server-side | **A** | `UserRole` + `core.permissions.HasWorkspace`; `WORKSPACE_DENIED` is recorded in the audit trail and asserted |
| Password change and reset | **A** for the flow, **B** for delivery | reset tokens, expiry and validators are tested; the shipped `EMAIL_BACKEND` is the console backend, so no farmer has actually received a reset mail from this build |
| Account closure request (farmer-initiated) | **A** | `GET/POST/DELETE auth/account/deletion-request/` + `admin/deletion-requests/*` decide endpoint, both tested |
| Tiered admin roles (super / operations / content / AI admin) | **C** | `adminpanel` has `AdminTier*` endpoints and they are tested; the tiers gate admin-panel surface visibility, not Django-permission separation across a real org chart |
| Object-level ownership on every record | **A** | `core.permissions.IsOwner`; per-app tests assert a second farmer cannot read or edit the first farmer's rows |

## 2. Farmer core records

| Capability | Status | Evidence |
|---|---|---|
| Farms CRUD, ownership enforced | **A** | `farms` (6 tests) |
| Crop records, summary and upcoming harvests | **A** | `crops` (5 tests) |
| Soil tests + derived guidance | **A** | `soil` (9 tests); guidance is rule-based over the stored values, and the page says it is not a lab result |
| Tasks / crop calendar with completion | **A** | `calendar_tasks` (12 tests) |
| Irrigation schedules, recommendations, completion | **A** | `irrigation` (25 tests) |
| Weather current + forecast for a farm | **B** | `weather` (13 tests) covers parsing, caching and validation against fixture payloads; the live Open-Meteo call from this environment has not been captured as evidence, and no forecast shown here has been reconciled against an IMD bulletin |
| Rain / frost alerts | **C** | rows exist only when `manage.py generate_weather_alerts` has run; nothing schedules it in this build |
| Farm finance ledger and profit/loss analytics | **A** | `farm_finance` (12) + `analytics` (12); every number is SQL over the account's own transactions |
| Reports (CSV / PDF) for farm, finance, crop performance | **A** | `reports` (12 tests), authenticated blob download in the UI |
| Notifications, unread counts, mark-all-read | **A** | `notifications` (17 tests) |

## 3. AI and machine learning

Full detail, including how each number was measured, is in `docs/ai-model-card.md`.

| Capability | Status | Evidence |
|---|---|---|
| Crop recommendation model (RandomForest) | **B** | a real `.joblib` artifact is loaded and `predict_top()` calls `predict_proba`; training used the public Kaggle `Crop_recommendation.csv` and reported accuracy 0.993 on a 440-row holdout. That number describes that dataset, **not** accuracy on Gujarat farms, and the model has not been reviewed by an agronomist |
| Plant disease classifier (TorchScript, 38 PlantVillage classes) | **B** | `disease_model.pt` loads and predicts; validation accuracy 0.967 on the official PlantVillage test split. Serving needs `torch`, which is *not* in the default `requirements.txt`, so on a fresh machine the endpoint answers 503 `model_unavailable`. Never tested against a photo taken on a phone in a field |
| Confidence gating / "needs review" path | **A** | `MIN_CONFIDENCE_HINT = 0.40` in `ai_engine/disease_detection/predictor.py`, asserted in `disease_detection` tests; low-confidence answers are labelled, not hidden |
| Multilingual AI assistant | **A** for the plumbing, **B** for the AI | conversations, messages and deletion are tested (`assistant`, 34 tests); every reply is stored as `mode="ai"` or `"fallback"`. The AI path needs `OPENAI_API_KEY`, which is unset in this build, so what has actually been produced here is the labelled knowledge-base fallback |
| Honest degradation when a model or key is missing | **A** | 503/`model_unavailable`, `workspace_not_granted`, and the fallback label are all asserted; no invented answers |
| Model version registry, drift monitoring, cost limits | **D** | `/admin/ai/health/` and `/admin/ai/alerts/` report *current* artifact and key state only |
| Expert validation workflow for high-risk advice | **C** | consultations and expert grants exist; nothing routes a low-confidence disease result to an expert queue automatically |

## 4. Marketplace, logistics and the service workspaces

| Capability | Status | Evidence |
|---|---|---|
| Produce listings, inquiries, seller replies, reviews | **A** | `marketplace` (24 tests) |
| Orders with accept / reject / complete / cancel | **A** | `orders` (23 tests) |
| Equipment catalogue, availability check, bookings, maintenance records, reviews | **A** | `equipment` (33 tests) |
| Transport bookings and delivery status | **A** | `logistics` (40 tests) |
| Warehouse / cold storage lots | **A** | `warehouse` (31 tests) |
| Cooperatives, member lists, bulk trading | **A** | `cooperatives` (52 tests) |
| Field officer visits, observations, follow-ups | **A** | `field_operations` (64 tests) |
| Support tickets, disputes, resolution | **A** | `support` (56 tests) |
| Payment processing | **D** | deliberately absent. Every order screen states "Order record only — no payment is processed by AgriSathi" |
| Mandi price feed from a real market | **B** | `market_prices` (10 tests) and `POST market-prices/refresh/` exist; `MARKET_DATA_API_KEY` is unset so the rows in this build are the seeded sample set, labelled as sample data with its source and date |
| e-NAM / AgriMarket integration | **D** | see §7 |

## 5. Wave-3 planning and protection layer

| Capability | Status | Evidence |
|---|---|---|
| Crop insurance policy records and claim tracking | **A** for the records, **B** for the advice | `insurance` (86 tests) covers submission, admin settle/decline and permissions. No insurer has received a claim from this system; it is a tracker, not a claim-filing integration |
| Produce traceability with QR lots + public verify page | **A** | `traceability` (113 tests, the largest suite here); `/verify/<code>` works with no account, and `TRACE_PUBLIC_BASE_URL` controls where a printed code points |
| Risk and yield planner | **A** | `planning` (108 tests); the projection band is arithmetic over the farmer's own harvest rows, which is why it is labelled as an estimate rather than a forecast |
| AI Farm Copilot daily brief | **A** | `copilot` (110 tests); reads only this account's rows and never writes unless the brief is saved |
| Action planner (rules → real calendar task → recorded outcome) | **A** | `action_planner` (77 tests); rules are documented in-app |
| Farm digital twin drawing | **A** | `farm_twin` (33 tests) |
| Offline sync queue with idempotent replay | **A** | `offline` (85 tests) on `client_batch_id` / `client_mutation_id`. **B** for the real case: nothing has been used on a phone with a signal drop mid-day |
| Append-only audit trail | **A** | `audit` (34 tests) — sign-ins, failures, refusals, role grants and revocations. **C** for breadth: business-state changes (a claim settled, a lot published) are not yet audit events |
| Admin control room in React | **A** | `adminpanel` (62 tests) and six pages: `/admin/users`, `/admin/verifications`, `/admin/marketplace`, `/admin/analytics`, `/admin/ai`, `/admin/audit` |

## 6. Interface, language and accessibility

| Capability | Status | Evidence |
|---|---|---|
| Four UI languages (English, हिन्दी, ગુજરાતી, मराठी) | **A** | `i18n` catalogue with `LANGUAGE_ORDER`; the choice persists to the profile |
| Voice input / read-aloud | **B** | `i18n/speech.js` + `i18n/VoiceControls.jsx` use the browser `SpeechRecognition` / `speechSynthesis` APIs. Never run on a low-cost Android phone, and Gujarati speech quality on those engines is unmeasured |
| Light / dark / system theme | **A** | `ThemeContext`, `theme_preference` on the profile |
| Screen-reader and keyboard posture | **B** | 388 `aria-*` attributes across the JSX and semantic landmarks, but no assistive-technology test pass and no WCAG/GIGW 3.0 conformance measurement |
| Text size control for older or low-literacy users | **D** | not present |
| Low-bandwidth mode / progressive web app | **D** | not present; the bundle is a normal Vite SPA build |
| SMS or IVR channel for farmers without a smartphone | **D** | not present |

## 7. Government integrations

The project's rule — do not claim an official integration that has not been authorised —
is followed literally here. **None of these are connected.**

| Integration | Status | What exists today |
|---|---|---|
| AgriStack (farmer / crop registry) | **D** | nothing. No adapter, no credentials, no written permission |
| iKhedut (Gujarat schemes portal) | **C** | the *content* need is met locally: `schemes` rows carry `source_verified_on` and point farmers to the official portal to apply. No API connection, and the UI never claims to submit an application |
| e-NAM / mandi feeds | **D** | as §4 |
| Soil Health Card / lab records | **C** | farmers type their own lab values into `soil-tests/`; no import from any official source, and the screen labels the data as farmer-entered |
| IMD weather warnings | **B/C** | Open-Meteo as the weather source; official IMD warning bulletins are not ingested |
| State AI Stack (Gujarat advisory / translation) | **D** | nothing |

What a real connection needs before any of this moves to A: a named authorised API, written
permission from the owning department, credentials held in the environment, and a reconciliation
test that compares a sample of returned rows against the source of truth.

## 8. IoT and hardware

| Capability | Status | Evidence |
|---|---|---|
| Authenticated telemetry ingestion (`POST irrigation/telemetry/`, `X-Device-Key`) | **A** | `irrigation` tests cover the key check, hashed-at-rest storage, validation bounds and the server-derived reading source (`device` for a node registered in `real` mode, `simulated` otherwise — never taken from the payload); protocol in `hardware/protocols/telemetry-v1.md` |
| Device registration, key rotation, reading history | **A** | endpoints tested; the plaintext key is returned exactly once |
| Sensor readings feeding the irrigation screen | **A** | `/irrigation/readings/?source=device` and the dashboard panels read the same rows |
| ESP32 firmware (`hardware/firmware/agrisathi_esp32.ino`) | **B** | written, reviewed, **never compiled in Arduino IDE and never flashed to a board**. Treat as a reviewed design, not a working device |
| Wiring, calibration, BOM | **C** | `hardware/documentation/*` — bench validation not done; prices are planning bands, not quotes |
| Desktop simulator (`hardware/gateway/simulate_device.py`) | **A** | stdlib-only, and run end to end again for this build against a live throwaway database (register → login → farm → device → telemetry): the reading landed as `source="device"` with `source_label="Real device"` and `GET /irrigation/readings/?source=device` returned it. `mode="real"` is what you register; `source="device"` is what the row stores |
| Automatic pump control | **D — deliberately** | no command channel exists in the protocol or the code. `safety.md` explains the interlocks that must be hardware-local before anyone is allowed to ask for this |
| Fleet management, device health, battery telemetry | **D** | nothing |

## 9. Engineering quality

| Item | Status | Count / note |
|---|---|---|
| Backend automated tests | **A** | 1,377 test methods: accounts 22, action_planner 77, adminpanel 62, analytics 12, assistant 34, audit 34, calendar_tasks 12, community 22, consultations 36, cooperatives 52, copilot 110, core 32, crops 5, disease_detection 20, equipment 33, farm_finance 12, farm_twin 33, farms 6, field_operations 64, insurance 86, irrigation 25, learning 18, logistics 40, market_prices 10, marketplace 24, notifications 17, offline 85, orders 23, planning 108, recommendations 15, reports 12, schemes 14, soil 9, support 56, traceability 113, warehouse 31, weather 13 |
| Frontend automated tests | **C** | 205 tests in 12 files, run with `npm test` (vitest + jsdom + Testing Library): format helpers 18, API helpers 20, signed-request pipeline 17, offline queue 23, navigation 9, glossary 12, language switch 11, `useApi` 10, `useList` 14, shared UI chrome 42, route gates 11, sign-in/registration screens 18. They found three real defects while being written (two glossary spellings that disagreed on screen, and the language menu unreachable before sign-in). Still only three of 60 pages are driven through a submit, no coverage floor is set, and nothing runs in CI |
| Versioned, documented API | **A** | `/api/v1/schema/` + `/api/v1/docs/`, 281 paths / 411 operations |
| Type checks / linting in CI | **D** | no CI pipeline in this repository |
| Security review | **C** | `docs/security-plan.md` §9 is an open, prioritised list — CSP, refresh-token blacklisting (`BLACKLIST_AFTER_ROTATION: False`), retention enforcement, and media access control are not done |
| Privacy / DPDP posture | **C** | `docs/privacy-plan.md`; consent capture, a personal-data export, and enforced retention are the named gaps |
| Backup + restore drill | **D** | no scheduled backup, no restore ever performed (see `deployment-guide.md` §7) |
| Production hosting, TLS, monitoring, on-call | **D** | deployment guide describes it; nothing is running |
| Load / concurrency testing | **D** | not performed |
| Field validation with real farmers | **D** | not performed — see `docs/pilot-plan.md` |

---

## 10. What the platform says about itself, run on 2026-10-25

`GET /api/v1/system/integrations/` reads the live environment rather than a config file, so its
output is the closest thing this project has to a machine-written status report. From a real run
against a server on a throwaway database:

| Integration | Reported | Meaning for a reviewer |
|---|---|---|
| `ai_assistant` | `configured: false`, `mode: "offline-knowledge-base"`, `missing_variable: "OPENAI_API_KEY"` | assistant answers in this build are the labelled knowledge-base set, not an AI model |
| `crop_model` | `configured: true` | `crop_model.joblib` loads and predictions are real (B in §3: trained on Kaggle data, not on Gujarat fields) |
| `disease_model` | `configured: true` | the TorchScript artifact loads here because `torch` is installed on this machine; a fresh install without it reports `configured: false` and the endpoint answers 503 |
| `weather` | `configured: true`, `mode: "open-meteo"`, "open-meteo works without an API key" | live forecasts are possible without a key; reconciliation against IMD has not been done (§2) |
| `market_data` | `configured: false`, `mode: "seeded-sample"`, `missing_variable: "MARKET_DATA_API_KEY"` | every mandi price on screen is labelled sample data with its source and date |

Also executed for this build, on this machine:

- `manage.py check` → no issues; `manage.py check --deploy` with `DJANGO_DEBUG=false` → the single
  expected `security.W021` HSTS-preload advisory, which this project leaves off deliberately.
- `manage.py test --parallel 4` → **Ran 1,377 tests — OK** in 389.6 s.
- `manage.py makemigrations --check --dry-run` → "No changes detected" (models and migrations agree).
- `manage.py spectacular --file openapi.yaml` → 281 paths, 411 operations, **0 errors**, 481
  cosmetic warnings; `GET /api/v1/docs/` → 200 HTML and `GET /api/v1/schema/` → 200 YAML.
- `generate_schema_doc.py` → `docs/database-schema.md`, byte-identical to the checked-in copy, so
  the schema document is current.
- `npm test` → **205 passed (205)** in 12 files in 4.85 s, no Django server running. Found three real
  defects while being written: two glossary entries whose spellings disagreed with each other on screen,
  and the language menu being unreachable (and untranslating its own label) before sign-in.
- `npm run build` → succeeded, 10.08 s, every routed page compiled.
- Device pipeline end to end: register → login → create farm → register device (`mode="real"`) →
  `POST /api/v1/irrigation/telemetry/` → row stored with `source="device"`, label "Real device",
  readable through `GET /api/v1/irrigation/readings/?source=device`.
- `_database_from_url()` → a `postgresql://user:p%40ss@host:5433/name` URL parses to the right
  Django settings and a non-Postgres scheme is refused with a clear message. Not tested against a
  live PostgreSQL server, because none is installed on this machine.

## 11. Reading this report as a whole

Counting the rows above (74 capability and checklist items, where a cell carries one label):
**41 A**, **8 B**, **9 C**, **16 D**. A few of those cells explain a split result in prose —
"the plumbing is tested, the real-world path is not" — which is the honest reading rather
than a second label. Two things follow from that shape, and they are worth saying out loud
in front of a department.

**The application layer is genuinely finished and genuinely tested.** Records, permissions,
workspaces, marketplace, traceability, offline sync, the admin control room and the audit
trail all have assertions behind them. This is not a mockup.

**Everything that touches the physical or official world is unverified.** The weather
source has not been reconciled, the models have never seen a field photo or a farmer's
soil, the firmware has never run on a chip, no reset email has been delivered, no backup
has been restored, and no government API is connected. Those are the B, C and D rows — and
they are exactly the rows that decide whether a platform can be relied upon.

The shortest honest sentence about this build: *a well-tested agricultural records and
advisory platform, running on a developer machine, whose real-world dependencies are
documented rather than proven.* The path from there to a pilot is `docs/pilot-plan.md`; the
path from there to production hosting is `docs/deployment-guide.md`.

## 12. Related documents

`docs/FEATURE_MAP.md` (feature → app → endpoint → page → service) ·
`docs/EXISTING_PROJECT_AUDIT.md` (the earlier audit this report supersedes on status
questions) · `docs/INTEGRATIONS.md` (key-by-key configuration) · `docs/ai-model-card.md` ·
`docs/security-plan.md` · `docs/privacy-plan.md` · `docs/architecture.md` ·
`docs/api-documentation.md` · `docs/database-schema.md` · `docs/deployment-guide.md` ·
`docs/pilot-plan.md` · `hardware/README.md`
