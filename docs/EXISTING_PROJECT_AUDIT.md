# AgriSathi — Existing project audit

Generated from the real codebase on 2026-10-22 by walking `config/urls.py`, every registered URL pattern, the model registry, `frontend/src/App.jsx`, and the dashboard metric builders.

## TL;DR

- **35 local Django apps**, **10 roles**, **~300 API routes**, **85 models**.
- Already implemented: all core role dashboards (Farmer, Buyer, Equipment Provider, Expert, Administrator) plus Field Officer, Transporter, Warehouse Operator, FPO/Cooperative Manager, Support Staff, and the wave-3 protection layer (Insurance, Traceability, Planning, Copilot, Offline sync, Audit).
- The **Admin dashboard already exists** (`/admin`) and shows 40+ live platform metrics, with deep links into Django admin for record editing.
- **Missing or partial**: a polished React verification/approval center, admin marketplace/order management screens, a crop-insurance-officer workspace, a quality-inspector workspace, agricultural-finance, drone-service, mandi-manager, seed-certification, input-distributor, research/ML-data, sustainability, and training-provider dashboards. Tiered admin roles (Super / Operations / Content / AI admin) are also not yet modelled.

---

## 1. Roles that already exist

| Role value | Label | Dashboard route | Backend apps |
|---|---|---|---|
| `farmer` | Farmer | `/dashboard` | farms, crops, recommendations, assistant, disease_detection, weather, soil, irrigation, calendar_tasks, farm_finance, marketplace, orders, equipment, insurance, traceability, planning, copilot, offline |
| `buyer` | Buyer | `/buyer` | marketplace, orders |
| `equipment` | Equipment Provider | `/provider` | equipment |
| `expert` | Agricultural Expert | `/expert` | consultations, learning, community |
| `admin` | Administrator | `/admin` | dashboards, audit, plus Django admin |
| `transporter` | Transporter | `/transport` | logistics |
| `warehouse` | Warehouse Operator | `/storage` | warehouse |
| `cooperative` | FPO/Cooperative Manager | `/cooperative` | cooperatives |
| `field_officer` | Field Officer | `/field` | field_operations |
| `support` | Support Staff | `/support` | support |

---

## 2. Essential admin modules from the blueprint vs reality

### 1. User & Role Management
- **What exists**: `accounts.UserRole` model records every role grant and approval state; `accounts/admin.py` exposes `FarmerProfile` and `UserRole` in Django admin; `/api/v1/platform/overview/` returns role-grant counts and pending verifications.
- **Gap**: no custom React page for searching accounts, suspending users, or changing roles. Those actions currently happen in Django admin (`/django/admin/`).

### 2. Verification & Approval Center
- **What exists**: `UserRole.is_approved=False` tracks unapproved grants; experts have a real verification/assignment flow in `consultations`.
- **Gap**: no dedicated admin queue UI for approving/rejecting role requests with a reason.

### 3. Marketplace Management
- **What exists**: `marketplace.ProduceListing`, `orders.Order`, `equipment.Booking`, and all related CRUD endpoints exist. The admin dashboard counts listings, orders, bookings, and order value.
- **Gap**: no admin React page to remove fraudulent listings, view order disputes, or refund/cancel orders as platform staff.

### 4. Platform Analytics & Reports
- **What exists**: `dashboards.services._admin` returns 40+ live SQL metrics; `/api/v1/platform/overview/`; `/api/v1/reports/*` (farm-summary, financial, crop-performance); CSV/PDF exports in `reports`.
- **Gap**: no charts for user registrations by region; no explicit "most-used AI feature" chart beyond the assistant fallback-share metric.

### 5. AI & ML Management
- **What exists**: admin dashboard shows `ai_answers`, `fallback_answers`, and fallback share; `assistant` stores every message with `mode=AI|FALLBACK`; crop recommendation and disease detection histories exist.
- **Gap**: no model-version registry, no API failure log beyond assistant fallback, no usage-limit/cost controls.

### 6. Security & Audit Logs
- **What exists**: `audit` app records LOGIN, LOGIN_FAILED, LOGOUT, REGISTER, WORKSPACE_SWITCH, WORKSPACE_DENIED, ROLE_GRANTED, ROLE_REVOKED; endpoints `/api/v1/audit/events/`, `/api/v1/audit/summary/`, `/api/v1/audit/admin-log/`; React page `/admin/audit`.
- **Gap**: the audit trail covers access-control events only, not business-state changes such as a claim being settled or a lot being published.

---

## 3. The 15 proposed specialized dashboards

| # | Dashboard | Status | Notes |
|---|---|---|---|
| 1 | Agricultural Finance | **Not implemented** | No loan/EMI/document-verification model. |
| 2 | Crop Insurance Officer | **Partial** | Admins can settle/decline claims, but there is no dedicated `insurance_officer` workspace. |
| 3 | Field Officer | **Implemented** | `field_operations` app + `/field` dashboard. |
| 4 | Drone Service | **Not implemented** | No drone/service-request model. |
| 5 | Warehouse & Cold Storage | **Implemented** | `warehouse` app + `/storage` dashboard. |
| 6 | Transport & Logistics | **Implemented** | `logistics` app + `/transport` dashboard. |
| 7 | Mandi & Market Manager | **Partial** | `market_prices.MarketPrice` exists, but there is no manager workspace for publishing/curating prices. |
| 8 | Seed Quality & Certification | **Not implemented** | No seed-batch/certification model. |
| 9 | Agricultural Input Distributor | **Not implemented** | No distributor catalog/stock/invoice model. |
| 10 | FPO & Cooperative Manager | **Implemented** | `cooperatives` app + `/cooperative` dashboard. |
| 11 | Research & ML Data | **Not implemented** | No dataset or model-version registry. |
| 12 | Sustainability & Water | **Partial** | Irrigation records exist; no sustainability dashboard. |
| 13 | Training & Education | **Partial** | `learning.Article` exists; no trainer workspace for courses/quizzes/certificates. |
| 14 | Customer Support & Dispute Resolution | **Implemented** | `support` app + `/support` dashboard. |
| 15 | Quality Inspection & Traceability | **Partial** | `traceability` app exists; no `quality_inspector` role or inspection reports. |

---

## 4. Blueprint core entities vs actual models

| Blueprint entity | Actual model | Status |
|---|---|---|
| User | `auth.User` | exists |
| UserProfile | `accounts.FarmerProfile` (+ `/auth/profile/` endpoint) | partial |
| UserRole | `accounts.UserRole` | exists |
| Farm | `farms.Farm` | exists |
| CropRecord | `crops.Crop` | exists |
| SoilTest | `soil.SoilTest` | exists |
| WeatherRecord | `weather.WeatherRecord` | exists |
| IrrigationRecord | `irrigation.IrrigationSchedule` / `IrrigationEvent` | exists |
| FarmTask | `calendar_tasks.FarmTask` | exists |
| Expense | `farm_finance.Transaction` | exists |
| HarvestRecord | `crops.Crop` (harvest quantity/status fields) | partial |
| CropListing | `marketplace.ProduceListing` | exists |
| PurchaseOrder | `orders.Order` | exists |
| EquipmentListing | `equipment.Equipment` | exists |
| EquipmentBooking | `equipment.Booking` | exists |
| ExpertProfile | inferred from `consultations.ConsultationRequest` and `learning.Article` authorship | partial |
| Consultation | `consultations.ConsultationRequest` | exists |
| Notification | `notifications.Notification` | exists |
| SupportTicket | `support.Ticket` | exists |
| AuditEvent | `audit.AuditEvent` | exists |

---

## 5. Recommended implementation phases

These phases keep the existing working code intact and only add what is missing.

### Phase 1 — Admin polish (low risk, highest visibility)
Build React admin pages that talk to existing models:
- `/admin/users` — search accounts, suspend/activate, view held roles.
- `/admin/verifications` — approve/reject pending `UserRole` grants with a reason.
- `/admin/listings` — moderate `ProduceListing` (remove/restore).
- `/admin/orders` — view orders and dispute status.
- `/admin/audit` already exists; extend it with filters if needed.

Backend additions: a small `adminpanel` app or extend `dashboards` with admin-only endpoints. Use Django groups for tiered roles (`super_admin`, `operations_admin`, `content_admin`, `ai_admin`) and gate new endpoints with them.

### Phase 2 — Insurance officer & quality inspector workspaces
- New role `insurance_officer` and workspace `/insurance-officer` for reviewing/submitting claim field inspections.
- New role `quality_inspector` and workspace `/quality` tied to `traceability.ProduceBatch`, with uploadable inspection reports.

### Phase 3 — New service-provider dashboards
New apps and workspaces only where they have distinct data:
- `finance` — loan applications, documents, status.
- `drone_services` — drone listings and spraying/survey requests.
- `mandi_manager` — publish/curate `market_prices` and market notices.
- `seed_quality` — seed batch records and certification documents.
- `input_distributor` — product catalog, stock, bulk orders.

### Phase 4 — Research & sustainability
- `research` — dataset/model-version registry, disease-image labeling.
- `sustainability` — water-usage and environmental-practice dashboard.

---

## 6. What to build first

**Start with Phase 1.** It reuses every existing model, needs no new database tables beyond optional Django groups, and turns the existing admin dashboard into the polished control room described in the blueprint. Once Phase 1 is running, Phase 2 (insurance officer + quality inspector) is the next best value because it extends the wave-3 features that are already fresh in the codebase.
