# AgriSathi Backend Conventions (MANDATORY for all module builders)

Project root: `AgriSathi/` (this repository)
Backend: `<root>/backend` — Python venv at `backend/.venv` (Django 6.1, DRF 3.18, simplejwt, pandas 3.0, sklearn 1.9).
Run commands from `backend/` with `./.venv/Scripts/python.exe manage.py ...`.

Already built and WORKING (do not modify except where explicitly allowed):
`config/`, `core/`, `accounts/`, `farms/`, `crops/` (17 tests passing).

## Existing apps you may reference by string label ONLY
- `accounts.User` — plain `settings.AUTH_USER_MODEL` = `auth.User`. Profiles: `user.profile` (`accounts.FarmerProfile`).
- `farms.Farm` — fields: owner(User FK), name, location, village, district, state, latitude, longitude, area(Decimal), area_unit, soil_type(choices: loamy/clay/sandy/silty/red/black/alluvial/laterite/other), irrigation_method(canal/borewell/drip/sprinkler/rainfed/river/other), notes.
- `crops.Crop` — farm(CASCADE, related_name="crops"), crop_name, variety, season(kharif/rabi/zayed/perennial/other), planted_date, expected_harvest_date, harvested_date, area, area_unit, status(planned/active/harvested/cancelled), notes.

Cross-app FKs MUST use string labels, e.g. `models.ForeignKey("farms.Farm", ...)` — never import another app's models module at top level.

## Shared infrastructure (use these)
- `from core.models import TimeStampedModel` — abstract, gives `created_at`/`updated_at`, ordering `-created_at`. All models extend it.
- `from core.permissions import IsOwner, IsOwnerOrReadOnly` — IsOwner checks `obj.owner` or `obj.farmer` or `obj.user == request.user`. If your model's owner field is named differently, override `has_object_permission` locally or add a property.
- `from core.pagination import StandardResultsPagination` — applied globally; list responses are `{count, next, previous, results}`.
- `from core.exceptions import ServiceUnavailableError` — raise when an optional integration (API key / model artifact) is missing; returns HTTP 503 `{success:false, error:{code:"service_unavailable", message, errors}}`.
- Global exception handler produces consistent `{success: false, error: {code, message, errors}}` on all DRF errors.
- Auth: JWT via simplejwt on all endpoints (`DEFAULT_PERMISSION_CLASSES = IsAuthenticated`) unless a feature is intentionally public-read.
- Filters: plain `django_filters` is NOT installed. Implement filtering in `get_queryset()` via `self.request.query_params` (`search`, `status`, `farm`, `crop`, `category`, date ranges etc.). Do NOT set `filterset_fields` (it has no effect and is misleading). Pagination `page_size` param supported.
- Money/quantities: `DecimalField(max_digits=12, decimal_places=2)` with validators; server-side validation for every operation.
- Multi-step writes (orders, stock): wrap in `django.db.transaction.atomic()` and use `select_for_update()`.
- Throttle scopes available: default anon 60/min, user 300/min, `chat` 20/min. For other scopes set `throttle_scope` only if it exists in settings, otherwise use `AnonRateThrottle`/defaults.
- Model paths for ML: use `settings.CROP_MODEL_DIR` / `settings.DISEASE_MODEL_DIR` (already configured, project-relative).

## File layout per app
`models.py`, `serializers.py`, `views.py`, `urls.py` (DefaultRouter or explicit path list; the app's `urls.py` is mounted at `/api/v1/` with NO prefix — include the full resource path in your own patterns), `admin.py` (register all models), `tests.py` (min. 6 meaningful tests: auth required, CRUD persistence, ownership isolation, validation failure, feature-specific logic), optional `services.py`, `management/commands/`.

## Notifications hook
`notifications/services.py` provides `notify(user, title, message, category="general", url="")` — safe to call, never raises. Call it on: order created/accepted/rejected/completed, booking approved/rejected/completed, task due today, alert generated.

## Frontend API contract (must match exactly)
- Base: `http://localhost:8000/api/v1/`
- Paginated lists: `{count, next, previous, results}`. Non-paginated action responses: plain JSON objects.
- Errors: `{success:false, error:{code,message,errors}}`.
- Dates ISO, decimals serialized as strings.
- Exact paths listed in your assignment — do not invent different ones.

## Verification loop (required before you finish)
From `backend/`:
1. `./.venv/Scripts/python.exe manage.py makemigrations <your apps>`
2. `./.venv/Scripts/python.exe manage.py migrate`
3. `./.venv/Scripts/python.exe manage.py test <your apps>` — must be fully green; fix and repeat.
From `frontend/`:
4. `npm test` — the vitest suite must be fully green. Any new shared component, hook, route gate or
   pre-sign-in screen gets a test; add one to `src/pages/<name>.test.jsx` when you drive a page through
   a submit. Use `src/test/render.jsx` (`renderSettled`) rather than hand-wiring providers.
5. `npm run build` — must still succeed.
Never claim tests pass without running them.
