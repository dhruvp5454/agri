# AgriSathi API documentation

Versioned REST API: **`/api/v1/`**. The authoritative, machine-readable contract is
generated from the code, not written by hand — this file explains the conventions and
points at the generated spec.

## 1. Getting the spec

| What | Where |
|---|---|
| Browse it | `GET /api/v1/docs/` (Swagger UI) |
| Download YAML | `GET /api/v1/schema/` |
| Regenerate to a file | `python manage.py spectacular --file openapi.yaml` (from `backend/`) |
| Generator source | `core/schema.py` (`AgriSathiAutoSchema`), configured in `settings.SPECTACULAR_SETTINGS` |

Current generated state: **281 paths, 411 operations, 0 generation errors**. The 481
remaining warnings are cosmetic — several unrelated choice fields share a name (`status`,
`priority`, `severity`, `role`), so their component enums get disambiguating suffixes. The
schema stays technically correct; no data or behaviour is missing because of them.

`AgriSathiAutoSchema` exists because most action endpoints are plain `APIView`s that build
a JSON envelope by hand instead of exposing a serializer. The spec records those request
and response bodies as free-form JSON objects rather than inventing field lists — and every
view that *does* declare a serializer (`GenericAPIView`, `serializer_class`,
`get_serializer`, `get_serializer_class`) still gets its exact schema. `TelemetrySerializer`,
for example, is published in full because the device contract must be precise for hardware
vendors.

## 2. Conventions

**Content type.** `application/json` everywhere; image upload endpoints
(`disease-detection`) accept `multipart/form-data`.

**Authentication.** JWT bearer, from SimpleJWT:

```
POST /api/v1/auth/login/          {"username": "...", "password": "..."}
     -> {"access": "...", "refresh": "...", "user": {...}}
POST /api/v1/auth/token/refresh/  {"refresh": "..."}
```

The profile itself is a separate call — `GET /api/v1/auth/profile/` or `/auth/me/` — not a
field on the login response.

Access tokens last `JWT_ACCESS_MINUTES` (default 120) and refresh tokens
`JWT_REFRESH_DAYS` (default 7), with rotation enabled — see `settings.SIMPLE_JWT`.
Send `Authorization: Bearer <access>` on every protected call.

**Devices do not use JWT.** `POST /api/v1/irrigation/telemetry/` authenticates with
`X-Device-Key`; see `hardware/protocols/telemetry-v1.md`.

**Success and failure share one shape.** Errors are normalised by
`core.exceptions.api_exception_handler`:

```json
{"success": false,
 "error": {"code": "validation_error",
           "message": "Invalid input.",
           "errors": {"soil_moisture": ["Ensure this value is less than or equal to 100."]}}}
```

Codes seen in practice include `validation_error`, `invalid_device_credentials`,
`not_authenticated`, `permission_denied`, `throttled`, `service_unavailable`.
`errors` holds per-field messages when there are any.

**Status codes.** `201` create, `200` read/action, `204` delete, `400` validation,
`401` unauthenticated or bad device key, `403` authenticated but the workspace grant or
ownership check failed, `404` not yours or not there — the API deliberately answers `404`
for another farmer's record instead of `403`, so ids cannot be probed for existence,
`429` throttled, `503` a real dependency is unavailable (e.g. no disease classifier
installed).

**Pagination.** Default page size 25, `?page_size=` up to 100
(`core.pagination.StandardResultsPagination`):

```json
{"count": 137, "next": "…&page=3", "previous": "…&page=1", "results": [ … ]}
```

**Filtering.** There is no global DRF filter backend; each view narrows its own queryset in
`get_queryset` from the parameters it documents in the spec. The names that recur across
the codebase are `?farm=`, `?crop=`, `?status=`, `?category=`, `?state=`, `?role=`,
`?search=`, `?ordering=`, `?date_from=`, `?date_to=`, `?mine=` and `?active=`.
Availability and history endpoints add their own, e.g. `?available=`, `?facility=`, `?days=`.

**Throttling** (`settings.REST_FRAMEWORK.DEFAULT_THROTTLE_RATES`):

| Scope | Limit | Applies to |
|---|---|---|
| `anon` | 60/min | unauthenticated calls, including device telemetry |
| `user` | 300/min | authenticated calls |
| `chat` | 20/min | assistant endpoints |
| `auth` | 30/min | login and password-reset endpoints |

Throttling uses DRF's default in-memory cache, so limits are per process until an external
cache is configured.

## 3. Endpoint groups

Path-segment counts from the generated spec (44 groups, 281 paths):

| Group | Paths | What lives there |
|---|---|---|
| `auth/` | 11 | register, login, token refresh, logout, password change/reset, profile, workspace switch, account deletion request |
| `admin/` | 26 | platform overview, user management, verification queue, marketplace moderation, analytics, AI/ML health, audit trail |
| `irrigation/` | 11 | schedules, recommendations, completion events, **devices**, readings, **telemetry** |
| `marketplace/`, `orders/`, `equipment/` | 24 | produce listings, orders, equipment inventory and bookings |
| `cooperative/` | 16 | FPO societies, members, bulk aggregation |
| `insurance/` | 15 | policies, claims, officer decisions |
| `planning/`, `planner/` | 26 | crop/planning records and the action planner |
| `field/` | 12 | field-officer visits, observations, follow-ups |
| `traceability/` | 10 | batches, events, QR verification, public lookup |
| `transport/`, `storage/` | 18 | logistics trips and fleet, warehouse facilities and bookings |
| `support/`, `notifications/` | 16 | tickets and escalation, in-app alerts |
| `consultations/`, `experts/`, `expert-availability/`, `expert-profile/` | 12 | expert Q&A and availability |
| `recommendations/`, `disease-detection/`, `assistant/`, `copilot/` | 13 | ML-backed advice, image diagnosis, chat, daily brief |
| `weather/`, `soil-tests/`, `crops/`, `farms/` | 14 | forecasts and alerts, soil records, crop cycles, farm ownership |
| `market-prices/`, `finance/`, `analytics/`, `reports/` | 16 | mandi prices, transactions, aggregates, exports |
| `schemes/`, `learning/`, `community/`, `tasks/` | 18 | government scheme information, articles, discussions, farm tasks |
| `offline/` | 7 | sync batch and mutation ledger for replayed queues |
| `audit/` | 4 | security event list, summary, admin log |
| `dashboard/`, `platform/`, `system/`, `twin/` | 6 | workspace statistics, platform overview, integration status, read-only farm twin |

## 4. Worked examples

List your farms:

```bash
curl -s http://127.0.0.1:8000/api/v1/farms/ \
  -H "Authorization: Bearer $ACCESS"
```

Register a sensor node and send one reading:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/irrigation/devices/ \
  -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"farm": 3, "name": "North plot node", "device_id": "AGR-001", "mode": "real"}'
# the response carries "api_key" exactly once; the server stores only its hash

curl -s -X POST http://127.0.0.1:8000/api/v1/irrigation/telemetry/ \
  -H "Content-Type: application/json" -H "X-Device-Key: agr_XXXX" \
  -d '{"device_id":"AGR-001","soil_moisture":28.5,"temperature":30.2,"humidity":64,"pump_status":"off","recorded_at":"2026-10-25T04:30:00Z"}'
```

Ask the assistant (throttled at 20/min), and note that a reply without a configured
provider is labelled `mode: "fallback"` rather than passed off as an AI answer:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/assistant/chat/ \
  -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"message":"માટીમાં કેટલા નાઇટ્રોજનની જરૂર?","language":"gu"}'
```

Check which external integrations are actually live right now (needs any signed-in token —
it reports configuration, not data):

```bash
curl -s http://127.0.0.1:8000/api/v1/system/integrations/ \
  -H "Authorization: Bearer $ACCESS"
```

## 5. Rules for adding endpoints

- New routes go under `/api/v1/` in the owning app's `urls.py`; breaking changes start
  `/api/v2/` so deployed devices keep working.
- Declare a serializer (or `@extend_schema`) so the spec carries real field names instead of
  a free-form object.
- Filter the queryset to the requester **before** anything else; never accept a role,
  ownership id, price or approval flag from the client as authoritative.
- Reuse the project error envelope and pick the status code that matches the failure —
  `404` for records that are not yours, `503` when a dependency is genuinely unavailable.
- Record an audit event for administrative and security-relevant state changes.
- Regenerate the schema and re-run `manage.py spectacular`; a new error count is a review
  finding, not a warning to ignore.
