# AgriSathi security plan

Status: **implementation record plus open findings.** Sections 1–8 describe controls that
exist in the code today, with file references. Section 9 lists what is still missing before
any public-sector deployment — that list is the reason this document exists, not decoration.

## 1. Identity and authentication

| Control | Implementation |
|---|---|
| Credential storage | Django's password hashing chain (PBKDF2 by default), never a custom scheme. |
| Password policy | `AUTH_PASSWORD_VALIDATORS`: minimum 8 characters, plus similarity, common-password and numeric-only rejection (`config/settings.py`). |
| Session tokens | SimpleJWT. Access lifetime `JWT_ACCESS_MINUTES` (default 120), refresh `JWT_REFRESH_DAYS` (default 7), rotation on refresh. |
| Login surface | `POST /api/v1/auth/login/` accepts `username`; failures answer generically and are recorded as `LOGIN_FAILED` audit events with the attempted name but never the credential (`accounts/views.py`). |
| Password recovery | Email token link, `PASSWORD_RESET_TIMEOUT` default **3600 s** (one hour, tighter than Django's 3-day default). |
| Password change | `POST /api/v1/auth/password/change/`, audited as `password_changed`. |
| Account closure | Owner-initiated request, withdrawable while pending; admin decision requires a written reason; on approval the account is anonymised (`adminpanel/services_accounts.py`). |

**Open finding:** `SIMPLEJWT` runs with `ROTATE_REFRESH_TOKENS = True` but
`BLACKLIST_AFTER_ROTATION = False`, and `token_blacklist` is installed but unused. A
stolen refresh token therefore stays valid for its full 7-day life even after rotation.
Enabling the blacklist is a configuration change plus a migration — see section 9.

**Open finding:** there is no account lockout or CAPTCHA. Throttling (30/min on the `auth`
scope) slows automated guessing but does not stop a patient attacker, and no
multi-factor option exists for administrators.

## 2. Authorisation

- **Roles are server-side grants.** `accounts.UserRole` carries per-role approval state;
  `core.permissions.HasWorkspace` / `AnyWorkspace` answer 403 with a plain-language message.
  React hiding a menu is presentation only; the API never depends on it.
- **Object ownership is enforced in the queryset**, not in the serializer
  (`get_queryset().filter(farmer=request.user)`), and foreign rows answer **404** rather
  than 403 so record ids cannot be probed for existence.
- **Privileged roles are not self-serve.** `SELF_SERVICE_ROLES` vs `CONTROLLED_ROLES` in
  `accounts/models.py`; registration rejects a controlled role outright.
- **Administrator remits are tiered** and every assignment is audited
  (`ADMIN_TIER_ASSIGNED`).
- **Client-supplied authority is never trusted:** role names, ownership ids, prices,
  approval states and `pump_status` provenance are all re-derived server-side. A reading's
  `source` comes from the device's registered mode, not from the payload.

Permission tests exist per app in each app's `tests.py` (1,377 tests currently pass),
including cross-user access attempts.

**Open finding:** permission coverage is broad but not formally audited endpoint-by-endpoint
against the 281 generated paths. A matrix of "endpoint × role → expected status" as a test
fixture would close this.

## 3. Device authentication (IoT)

- Per-device secret generated at registration, returned **once**, stored only as a hash
  (`Device.set_key` / `check_key` using Django's `make_password` / `check_password`).
- Key rotation invalidates the previous key immediately.
- The telemetry view clears `authentication_classes`, so a device is not a user and cannot
  reach user endpoints.
- Unknown id, deactivated device and wrong key all produce the same 401 sentence — no
  enumeration signal.
- Anonymous throttle (60/min) bounds brute-force attempts.
- Every measurement is range-validated; a payload with no measurement is rejected; a future
  timestamp is rejected.

**Open finding:** the reference firmware sends the key over plain HTTP on LAN and, when TLS
is enabled, currently allows a non-verifying client (`setInsecure()`), which is
man-in-the-middle vulnerable. Production needs a pinned CA bundle or the device's own
client certificate. Nothing in the server prevents TLS mis-configuration today.

## 4. Application security

| Area | Control in code |
|---|---|
| SQL injection | Django ORM parameterisation throughout; no raw string interpolation into queries. |
| XSS | React escapes rendered values; API responses are JSON; `SECURE_CONTENT_TYPE_NOSNIFF = True`, `X_FRAME_OPTIONS = "DENY"`. |
| CSRF | `CsrfViewMiddleware` enabled; the API is bearer-token based for browsers' cross-origin calls, with CORS restricted to explicit origins. |
| CORS | `CORS_ALLOWED_ORIGINS` from `FRONTEND_URL` only, with credentials; no wildcard. |
| Uploads | `disease_detection` validates the file's actual image content and rejects non-images (`tests.py` asserts a `text/plain` upload is refused) before preprocessing. |
| Error leakage | One normalised envelope via `core.exceptions.api_exception_handler` — `{"success": false, "error": {"code","message","errors"}}` — no stack traces in client responses. |
| Secrets | `.env` only; `.gitignore` excludes `.env`, `.secret_key`, `db.sqlite3` and `media/`. `SECRET_KEY` falls back to a per-install generated file so two checkouts cannot mint each other's tokens. The frontend bundle carries only `VITE_API_BASE_URL` — no provider keys. |
| External calls | Weather, mandi and AI providers are called **from the backend**; keys never reach the browser. |

**Open findings:**
- **No Content-Security-Policy** header and no `Sec-Fetch`/`Referrer-Policy` hardening.
- **No upload size ceiling configured** (`FILE_UPLOAD_MAX_MEMORY_SIZE` /
  `DATA_UPLOAD_MAX_MEMORY_SIZE` are at Django defaults) — a large image is a cheap DoS.
- **Media is served from local disk** (`MEDIA_ROOT`) with no per-user signed URLs; on a
  shared host, disease photos and avatars are reachable by anyone who can guess a path.
- **Throttling uses DRF's in-memory cache**, so limits are per process and reset on restart.

## 5. Transport security

Production (`DJANGO_DEBUG=false`) now enables, in `config/settings.py`:

```
SECURE_SSL_REDIRECT (env-overridable)   SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS          SESSION_COOKIE_SECURE / CSRF_COOKIE_SECURE
SESSION_COOKIE_HTTPONLY                 SESSION_COOKIE_SAMESITE / CSRF_COOKIE_SAMESITE = Lax
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

`manage.py check --deploy` with `DEBUG=false` currently reports **one** issue:
`security.W021` (HSTS preload disabled). Preload is left off deliberately — submitting a
domain to the browser preload list is effectively irreversible and must be a documented
decision by whoever owns the domain, not a default in a student project.

Development keeps `DEBUG=true` as the `.env.example` default and is explicitly not a
deployment configuration.

## 6. Audit trail

`audit.AuditEvent` records, at minimum: `login`, `login_failed`, `logout`, `register`,
`workspace_switch`, `workspace_denied`, `role_granted`, `role_revoked`,
`verification_approved`, `verification_rejected`, `admin_tier_assigned`, `account_suspended`,
`account_reinstated`, `account_deactivated`, `account_deletion_requested` / `withdrawn` /
`rejected`, `account_closed`, `password_changed`, `password_reset`, `listing_removed`,
`listing_restored`, `order_cancelled`, `booking_cancelled`, `report_exported`.

Read surfaces: `/api/v1/audit/events/`, `/api/v1/audit/summary/`, `/api/v1/audit/admin-log/`
and the `/admin/audit` screen. Failure paths are recorded too — a trail with only successes
is not a trail.

**Open finding:** audit covers access-control and moderation actions well, but several
business-state changes (an insurance claim decision, a traceability batch publication, a
scheme-content edit) are recorded in their own app rows rather than as audit events. A
department will want one queryable trail.

## 7. Privacy engineering

Covered in detail in [`privacy-plan.md`](privacy-plan.md). The security-relevant points:
order payloads expose usernames only (never email or phone), farm ownership is checked
before any child record is drawn, and account closure anonymises personal data while
retaining financial and audit history.

## 8. Availability and recovery

- Database: SQLite (dev, 20 s busy timeout) or PostgreSQL via `DATABASE_URL`.
- Offline resilience for *users*: browser queue replayed idempotently through
  `offline.SyncBatch` / `SyncMutation`, keyed by client-supplied ids so a resend cannot
  double-apply.

**Open finding:** there is **no backup or restore procedure implemented in this repository**
— no dump script, no rotation, and no restore test. For a pilot holding real farm records
this is the highest-severity operational gap after TLS.

## 9. Prioritised remediation list

Worth doing before a demonstration to a department, in order:

1. **Backups and a tested restore** for whatever database actually holds pilot data, with
   a written recovery time and a rehearsal.
2. **Enable refresh-token blacklisting** (`BLACKLIST_AFTER_ROTATION = True`, run the
   `token_blacklist` migrations already in `INSTALLED_APPS`).
3. **Upload size limits and private media storage** (or signed URLs) before real farmer
   photos enter the system.
4. **TLS for devices**: remove `setInsecure()` in favour of a pinned CA or client
   certificates; refuse non-TLS telemetry hosts outside a lab network.
5. **Content-Security-Policy** and the remaining response headers.
6. **Endpoint × role permission matrix test** generated from the OpenAPI schema.
7. **External cache** (Redis) so throttling is cluster-wide, paired with the worker queue
   only when notifications become real.
8. **Administrative MFA** and lockout on the auth scope.
9. **Independent security assessment** — a self-review is not an audit; GIGW 3.0 and the
   department's own cert-in-charge process expect an external reviewer.
10. **Written incident-response plan**: who is called, how accounts are frozen, how farmers
    are notified, and how the repository of findings is kept.

## 10. Compliance posture

AgriSathi is **not** certified against anything. Before public-sector use, review with the
appropriate adviser: the Digital Personal Data Protection Act, 2023 and its rules
(consent, purpose limitation, correction and erasure rights, breach notification), the
Guidelines for Indian Government Websites and Apps 3.0 (accessibility, quality, security,
lifecycle), and the hosting, procurement and security-clearance requirements the sponsoring
department imposes. Meeting section 9 gets a proposal to the point where those reviews can
begin; it does not substitute for them.
