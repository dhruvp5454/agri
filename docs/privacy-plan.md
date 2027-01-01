# AgriSathi privacy plan

Purpose: state exactly what AgriSathi knows about a person, who can see it, what the person
can do about it, and — equally important — what this build does **not** yet provide.
Written for a departmental reviewer, so every claim names its code or admits its absence.

## 1. Personal data collected

| Category | Fields, from the models | Why it is collected |
|---|---|---|
| Identity you type | `auth.User.username`, `first_name`, `last_name`, `email`; `accounts.FarmerProfile.full_name`, `phone`, `location`, `state` | Signing in, contact between farmers and the counterparties they chose, and district-level service statistics. |
| Account settings | `preferred_language`, `theme_preference`, `active_role`, `account_state`, `farming_experience_years` | Language and workspace behaviour; state for suspension/closure. |
| Role grants | `accounts.UserRole` (role, approval state, granting administrator) | Server-side authorisation and verification evidence. |
| Land and production | farms (name, village, district, state, optional latitude/longitude, area, soil type, irrigation method), crops, soil tests, weather-linked records, irrigation schedules, tasks, sensor readings | The service itself: advice, records and reports the farmer asks for. |
| Commercial activity | listings, enquiries, orders, bookings, `farm_finance` transactions, delivery addresses | Marketplace and record-keeping between consenting counterparties. |
| Uploaded media | disease-check images (`MEDIA_ROOT`), profile avatars | Diagnosis requests and profile display. |
| Conversations | `assistant.Conversation` / `Message` including language, content, and whether the reply was `ai` or `fallback` | Continuity of the farmer's own questions. |
| Support and grievance | tickets, consultations, field visit observations, follow-ups | Service delivery and accountability. |
| Security trail | `audit.AuditEvent` — sign-ins, failed sign-ins, workspace grants/denials, verification decisions, suspensions, exports | Accountability for administrative action. |
| Device telemetry | `irrigation.Device` (id, hashed key, mode) and `SensorReading` rows | Irrigation monitoring the farmer registered the node for. |

**Not collected:** payment card or bank details (AgriSathi processes no payment), Aadhaar or
any government identity number, caste or religion, precise real-time location, and no
tracking or advertising scripts. There is no identity verification against an official
farmer registry, and the app does not claim one.

## 2. Lawful basis and consent

The intended basis for a government pilot is **consent, obtained at the point of use, in a
language the farmer reads**.

**Current state: consent capture is not implemented.** There is no consent checkbox, no
privacy notice screen, and no consent record model. The registration form collects the
fields in section 1 and links to nothing that explains use. This is the single most
consequential privacy gap in this build, and a DPDP review will stop here first.

Required before any real farmer is onboarded:

1. A `Consent` model recording, per user: what was disclosed, in which language, the
   version of the notice, the date and channel (in-app, field-officer-assisted, oral with
   witness), and how/when it was withdrawn.
2. A plain-language notice in Gujarati, Hindi and English — short sentences, purpose per
   data category, who sees it, retention, and how to complain.
3. Separate, unticked consent for anything beyond service delivery: publishing a listing
   with contact details, sharing a photo with an expert, or district-level statistics that
   could identify a smallholder.
4. A field-officer-assisted oral-consent path, because some farmers will not read the screen.

## 3. Who can see what

Enforced in the API, not in the interface:

- **Farm records:** owner only. `IsOwner` plus queryset filtering by `farmer` / `owner`;
  another farmer's id answers **404**.
- **Orders and listings:** the two counterparties see each other's **usernames only** —
  `orders/serializers.py` deliberately excludes email and phone, and states on the payload
  that no payment is processed here.
- **Administrators:** platform aggregates, verification queues, moderation and audit.
  Individual farmer records are edited in the administrative backend, and each such action
  is audited. Sensitive personal data is not surfaced in dashboards.
- **Field officers and experts:** only the farmers and cases assigned to them.
- **Public:** only the traceability verification page `/verify/<code>`, showing batch
  events, not the farmer's identity or contact details.

## 4. Data minimisation and quality

- Fields the service does not use are not asked for; area, soil type and village are
  optional on many records rather than mandatory.
- Provenance travels with the data: `SensorReading.source` (real vs simulated device),
  `MarketPrice.source` (agmarknet vs sample-seed), `assistant.Message.mode` (ai vs
  fallback), `Scheme.source_verified_on`. A reviewer can tell measured from invented, which
  is what "quality" means for agricultural advice.
- Corrections are ordinary edits; some financial rows retain history so accounts still
  reconcile against what was actually recorded.

**Open gap:** there is no field-level retention rule. Sensor readings and assistant messages
accumulate without a stated expiry, and no purge job exists.

## 5. Farmer rights, as implemented

| Right | Status in this build |
|---|---|
| Access / know what is held | Partial — a farmer sees their own records across the app, and `/api/v1/auth/me/` + `/auth/profile/` show identity fields. |
| Correction | **Implemented** — edit screens for profile, farms, crops, soil, tasks, finance, listings. |
| Erasure / withdrawal | **Partly implemented.** Settings → **Request account closure** signs the user out and marks the profile pending; the owner can **withdraw** the request (`GET`/`POST`/`DELETE /api/v1/auth/account/deletion-request/`). An administrator approves or declines with a mandatory reason. On approval personal identifiers are anonymised; financial and audit rows are kept so other parties' records remain reconcilable — a documented, deliberate limitation on erasure. |
| Data portability | **Not implemented.** There is no single "download all my data" export; `/reports` exports only farm, finance and crop-performance views. |
| Grievance redressal | **Implemented** as support tickets with status and escalation (`/support`), and complaints surfaced in the admin queue. No named grievance officer or statutory response deadline yet. |
| Breach notification | **Not implemented** — no procedure, no template, no contact path. |

## 6. Security dependencies

Privacy depends on the controls in [`security-plan.md`](security-plan.md): server-side
authorisation, hashed device keys, the one-hour password-reset window, `X-Frame-Options:
DENY`, and (in production) HTTPS with HSTS and secure cookies. Two of the open findings
there directly affect privacy: media files served from local disk without per-user signed
URLs, and refresh tokens that survive rotation for their full 7-day life.

## 7. Third parties and cross-border transfer

- **Weather:** Open-Meteo. Outbound request carries coordinates/location only, no identity.
- **Mandi prices:** data.gov.in Agmarknet resource, server-side API key.
- **AI provider (optional):** an OpenAI-compatible endpoint. The assistant's message text
  leaves the server. If a deployment must keep farmer questions in-country, this is the
  switch to disable — `OPENAI_API_KEY` unset, and the assistant answers from the local
  knowledge base with `mode: "fallback"` labelled as such.
- No analytics, advertising, social-plugin or CDN tracking code is embedded.
- No data is knowingly transferred outside India by design; whether the chosen AI provider
  processes in India is a **deployment-specific fact that must be verified and documented
  per contract** before a government pilot, and the provider's terms must be attached to the
  proposal.

## 8. Retention proposal (to be adopted, not currently enforced)

| Data | Suggested retention | Reason |
|---|---|---|
| Identity fields, active account | Life of account + 90 days grace | Reinstatement without re-registration. |
| Anonymised closed accounts | Anonymised row retained indefinitely; identifiers erased | Audit continuity. |
| Financial and order records | Statutory accounting period set by the sponsoring department | Reconciliation and dispute handling. |
| Sensor readings | 24 months, then aggregate | Enough for seasonal analysis without growing forever. |
| Assistant conversations | 12 months | Question history is useful; older content is not. |
| Disease photos | 12 months unless the farmer keeps a case | Personal media should not linger. |
| Audit events | As long as the platform exists | Accountability is the point of the trail. |
| Support tickets and complaints | 3 years after resolution | Grievance review windows. |

## 9. Accessibility of privacy information

A notice nobody reads is not consent. Requirements for the notice UI, tracked as open work:
Gujarati-first wording, one screenful, an audio version using the existing voice controls,
and a printable one-page version a field officer can read aloud and record as oral consent.

## 10. What a department should ask this project for

1. The `Consent` model plus notice versions, in section 2's form.
2. A retention job enforcing section 8, with a test proving old rows are actually purged.
3. A bulk personal-data export endpoint for portability.
4. A documented breach-notification procedure with names and timelines.
5. A Data Protection Impact Assessment for the pilot district, signed by the sponsoring
   officer.
6. Confirmation of where the optional AI provider processes data, or the assistant running
   with the provider disabled.

Items 1–4 are code work; 5–6 are process work this repository cannot do for you.
