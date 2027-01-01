# Integrations requiring an external API key or a trained model

Everything in AgriSathi is wired end to end, but five capabilities depend on something this
repository cannot ship: a paid API key or a model file. Each one degrades to an honest state —
never a fabricated number, never a random "prediction". A sixth optional integration, password-reset
email, uses Django's console backend by default and needs an SMTP account only for real delivery.

| # | Feature | Variable / artifact | Without it | With it |
|---|---|---|---|---|
| 5 | AI Crop Recommendation | `backend/ai_engine/crop_recommendation/artifacts/*.joblib` (included in this archive; gitignored, so retrain after a fresh clone) | HTTP 503 + "Run `python manage.py train_crop_model`" | Real RandomForest top-3 predictions with per-crop probabilities and stored history |
| 6 | AI Farming Assistant | `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | Labelled offline knowledge-base answers (20 curated agronomy topics), response carries `"mode": "fallback"` | Provider-backed chat in en/hi/gu/mr with farm context, timeouts, clean 502 + retry |
| 7 | Plant Disease Detection | `backend/ai_engine/disease_detection/artifacts/disease_model.pt` + `disease_model_meta.json` (included in this archive; serving needs PyTorch installed) | HTTP 503 "no trained classifier installed" with install instructions | Image validated, preprocessed and classified with confidence + management guidance |
| 8–9 | Weather & Alerts | none required (default `open-meteo`); optional `WEATHER_PROVIDER=openweathermap` + `WEATHER_API_KEY` | Works out of the box; alert generation uses real forecast values | Swap provider in `.env`, same contract |
| 13 | Mandi Prices | `MARKET_DATA_API_KEY` (data.gov.in agmarknet) | Seeded sample prices, each row flagged `is_sample_data: true` with observation date | Live fetch into the same `MarketPrice` table, source recorded |

## Configure them

```powershell
cd C:\path\to\AgriSathi\backend
Copy-Item .env.example .env
notepad .env
```

```ini
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
MARKET_DATA_API_KEY=...
```

Restart `python manage.py runserver` after editing `.env`. Frontend restart is not required —
keys never reach the browser. Check what the backend actually sees at
**`GET /api/v1/system/integrations/`** (used by the Settings page).

## Password-reset email (SMTP optional)

`backend/.env.example` ships the console backend:

```ini
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
PASSWORD_RESET_TIMEOUT=3600
```

With that default, `POST /api/v1/auth/password-reset/` prints the reset link in the runserver
window instead of sending mail. Nothing else changes: the request is enumeration-safe, the link is
single-use and expires after `PASSWORD_RESET_TIMEOUT` seconds. For real mail set:

```ini
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...
EMAIL_USE_TLS=true
DEFAULT_FROM_EMAIL=AgriSathi <no-reply@example.com>
```

Restart the backend afterwards. A failed SMTP send is logged but never reported to the caller,
because the response must not reveal whether the address exists. The Settings page does not claim
email is configured; the reset form tells the user to check their inbox, and local installs say the
link is printed in the server window.

## Train the crop model (no key needed)

```powershell
cd C:\path\to\AgriSathi\backend
.\.venv\Scripts\Activate.ps1
python manage.py train_crop_model
```

Prints accuracy + classification report, writes `crop_model.joblib`, `label_encoder.joblib`,
`model_meta.json`. Dataset provenance and limits: `ai_engine/crop_recommendation/DATASET.md`.

## Install a disease classifier

See `backend/ai_engine/disease_detection/install_model.md`. The pipeline accepts a TorchScript
`disease_model.pt` (what `manage.py train_disease_model --framework torch` writes, the default), a
saved sklearn joblib, or a Keras `.h5`, in that selection order. Every form is described by a
matching `disease_model_meta.json` when the class list cannot be recovered from the file itself (the
`.pt` and `.h5` cases); the class list, preprocessing size and framework come from those files, so a
placeholder cannot be passed off as a working classifier. PyTorch and TensorFlow are optional extras
that are not installed by default — a `.pt` artifact without PyTorch answers HTTP 503 rather than
guessing. Uploading images is stored privately under `backend/media/`.

## Features that need nothing at all

The **AI Farm Action Planner** (`/planner`, `/api/v1/planner/*`) is deliberately not in the table
above: it calls no external service, loads no model file and reads no key. Every suggestion is a
documented rule (`action_planner/services.py`, versioned as `RULE_VERSION`) evaluated over this
account's own rows, and it consumes the *cached* `WeatherRecord` rather than fetching a forecast —
so a farm whose cache is older than the documented window gets a data-gap card instead of weather
advice, even when Open-Meteo itself is reachable. Its cost ranges come only from
`farm_finance_transaction` rows the farmer recorded. `GET /api/v1/system/integrations/` therefore
says nothing about the planner, and `GET /planner/sources/` is the endpoint that reports what it
actually read.

The **Smart Farm Digital Twin** (`/twin`, `/api/v1/twin/*`) also needs nothing: it is a read model
computed from the account's own farms, crops, tasks, soil tests, weather cache, ledger and saved
health rows. It draws a schematic, not a survey or satellite map, and renders the API's
`limitations` list on the page.

**Sensor devices** need no third-party service. A farmer registers a device under Irrigation →
Devices; the API returns its key exactly once and stores only a Django password hash. The hardware
then posts measurements to `POST /api/v1/irrigation/telemetry/` with `device_id` and `X-Device-Key`
(no user session). The endpoint accepts soil moisture, temperature, humidity and pump status only —
there is no command channel — and labels each reading `device` or `simulated` according to the
device's registered mode. Losing the key does not expose readings: rotate it in the UI and update
the hardware.

## Verifying from the UI

Pages that need an unavailable integration render an explicit "Not available right now" card with
the exact missing variable or command (see `core/exceptions.py::ServiceUnavailableError`). The
Settings page lists every integration as **Ready** or **Not configured** straight from the backend,
so you always know which feature is real versus falling back.
