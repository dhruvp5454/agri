# AgriSathi user manual (English)

Written from the routes and forms that exist in this build. Screen labels are quoted
exactly as the interface shows them, so you can match this manual to your phone.

---

## 1. What AgriSathi is

- A place to keep your farm records: farms, crops, soil tests, irrigation plans, tasks,
  expenses and income.
- A place to get advice: crop recommendation from a trained model, a plant-disease photo
  check, a question-answering assistant, and a daily brief built from your own records.
- A place to see weather, mandi prices, scheme information and expert consultations.
- A marketplace record system: produce listings, buyer enquiries, orders, equipment
  rentals and bookings.
- Multilingual: English, हिन्दी, ગુજરાતી and मराठी interface languages.

## 2. What AgriSathi is not

Stating this plainly matters, because acting on a wrong assumption costs a farmer money.

- **It does not pay anyone, and it does not take payment.** Orders are records only. Every
  order response carries the note: *"Order record only - no payment is processed by
  AgriSathi."* You settle money with the other party directly.
- **It does not approve subsidies or insurance claims.** The Schemes screens show
  information, eligibility, required documents, steps and the official application link.
  The application itself happens on the government portal (for example iKhedut), not here.
- **It is not a government-verified farmer identity.** An AgriSathi account proves you
  signed up. It is not a record-of-rights check and not an official farmer registry entry.
- **It does not switch your pump on or off.** Sensor devices report soil moisture,
  temperature, humidity and the pump state they observe. There is no remote pump control.
- **Disease detection can refuse to answer.** If no image classifier is installed on the
  server, the photo check says it cannot analyse the photo. It will not guess a disease.

---

## 3. Getting an account

Open the site, then **Register**. The form asks for:

| Field | What to enter |
|---|---|
| Username | Your login name. Letters, numbers and some symbols; must be unique. |
| Email address | Needed for password recovery. |
| First name, Last name | As on your documents. |
| Password | At least 8 characters, not only numbers, not a common password. |
| Confirm password | Type the same password again. |
| Role | Pick your workspace. **Farmer**, **Buyer**, **Equipment Provider**, **Transporter** and **Warehouse Operator** can be chosen by you. |

Roles that touch other people's money or the government workflow — **Agricultural Expert**,
**Field Officer**, **Support Staff**, **FPO/Cooperative Manager**, **Administrator** — are
not selectable here. An administrator grants them after checking your credentials. If you
need one, register normally and ask an administrator or support.

### Signing in

**Login** takes your **username** (not your email) and password.

### If you forget your password

1. Open **Forgot password** and enter your **email address**.
2. You receive a reset link. The link expires after one hour.
3. Open the link, enter the new password twice, and sign in.

If your operator runs the demo locally instead of on a real server, the reset email is
printed in the server window rather than sent — ask the person running the system for the link.

### Workspaces

One account can hold several roles. The workspace you are using decides what you see.
Switch it from the account menu (Settings → workspace). Every switch is recorded, and a
workspace you do not hold is refused by the server, not merely hidden.

### Signing out

Use **Sign out** in the account menu. This invalidates your session on that device; the
access token on a shared phone stays valid until it expires (about two hours by default),
so on a borrowed device, sign out and let the token expire before handing it back.

---

## 4. Language, voice and accessibility

- Change language with the **Language menu** (top bar). Languages: English, Hindi,
  Gujarati, Marathi.
- **Voice controls** (microphone and speaker buttons) use your browser's speech
  recognition and speech synthesis. They work only if your browser supports them and a
  matching voice is installed on the phone. Chrome and Android WebView are the most
  reliable. If your device has no Gujarati voice, the buttons report that rather than
  pretending to speak.
- Text scales with your phone's font settings, and controls are reachable by keyboard.
- On a slow connection, screens show a loading state, then either data or an explicit
  "nothing found" message. A blank number never means zero.

---

## 5. Farmer workspace

You reach it at `/dashboard`. Everything below is scoped to **your** farms and rows.

### Farms — `/farms`

Add a farm with a name, location, village, district, state, area and unit, soil type and
irrigation method. Latitude/longitude are optional; they enable map-linked views. A farm
belongs to you, and the device, crop and soil screens only offer farms you own.

### Crops — `/crops`

One record per crop cycle: which farm, which crop, sown date, expected harvest, status.
Harvest quantity is recorded on the crop row. This is your season history.

### Soil — `/soil`

Enter soil-test results (N, P, K, pH and the rest of the fields the form shows) with the
test date. These records feed the crop-recommendation form.

### Weather — `/weather`, `/alerts`

Forecasts come from Open-Meteo and are shown with the provider and observation time.
`/alerts` lists weather advisories for your location. When the weather service cannot be
reached, the screen says so instead of showing yesterday's numbers as today's.

### Irrigation — `/irrigation`

Two tabs.

- **Schedules**: a plan per farm or crop — method, how many days between irrigations
  (1–60), how much water per event in your own words, and the next due date. The form
  records which inputs the recommendation used. Mark an event done to log it; you can note
  metered water only if you actually meter it.
- **Sensor devices**: register a node with a name, the device id your hardware sends
  (for example `AGR-001`), and whether it is **Real hardware** or a **Simulated / test
  device**. On saving, the screen shows a device key **once** — copy it into the hardware.
  It cannot be shown again; use **Rotate key** if it is lost. Open a device to see its
  readings, last-seen time and count.

Simulated readings are stored and displayed as simulated. They are never presented as
field data.

### Crop recommendation — `/recommendations`

Enter soil N, P, K, pH, temperature, humidity and rainfall. The trained model lists
candidate crops for those conditions. Treat it as a shortlist to check against your own
knowledge of the field, not a decision.

### Plant disease check — `/disease-detection`

Upload a leaf photo. You get the top matches with confidence. Two honest limits:
only the crops and diseases the installed classifier supports can be answered, and a
low-confidence result is marked for review by an agricultural expert rather than presented
as a diagnosis. A photo is not a substitute for an expert who can see the whole plant.

### Assistant — `/assistant`

Ask an agriculture question in your language; conversations are saved so you can return to
them. When the AI provider is configured, the reply is marked as an AI answer. When it is
not configured or unreachable, you get a **knowledge-base** answer, labelled as such, and
the screen tells you why. A fallback answer is a document, not a model opinion.

### Daily brief, twin and planner — `/copilot`, `/twin`, `/planner`, `/planning`

- `/copilot` assembles today's brief from your own rows: what needs attention, what is due.
  Any source it could not read is shown as unavailable with the reason, never as zero.
- `/twin` draws your farm, plots and crops read-only. A farm id belonging to someone else
  answers "not found".
- `/planner` and `/planning` turn your records into upcoming actions and season plans.

### Tasks — `/tasks`

Farm activities with dates and status — the reminder list that keeps a season organised.

### Market and money — `/mandi`, `/finance`, `/analytics`, `/reports`

- `/mandi` shows mandi prices **with market, date and source**. Without a configured
  data.gov.in key, live prices are unavailable and the screen says so; seeded sample rows
  are labelled as sample data.
- `/finance` records expenses and income per farm.
- `/analytics` summarises your own transactions and cycles.
- `/reports` produces farm summary, financial and crop-performance views with CSV/PDF
  export for your own records.

### Selling and buying — `/marketplace`, `/my-listings`, `/inquiries`, `/addresses`, `/orders`

Create a listing with crop, quantity, grade, harvest date and location. Buyers find it,
send an enquiry, and an order record is created. `/orders` tracks status. Remember:
**payment happens outside AgriSathi**.

### Equipment — `/equipment`, `/bookings`

Browse machines available near you and request a booking; providers accept or decline.
Your own bookings and their status are under `/bookings`.

### Schemes and insurance — `/schemes`, `/insurance`

Scheme cards show eligibility, benefits, required documents, application steps, the
official link, and **the date the information was last verified**. Check that date: if it
is old, confirm on the government portal before you rely on it. `/insurance` keeps policy
and claim records; claim decisions are made by the insurer, not by this app.

### Expert help — `/consultations`

Send a question to a verified agricultural expert, attach what you observed, and follow the
case history. `/learning` holds articles, `/community` holds moderated farmer discussions.

### Traceability — `/trace`, `/trace/<code>`

Publish a batch and generate a QR code. Anyone scanning it reaches the public
`/verify/<code>` page for that batch's recorded events.

### Notifications, offline, help — `/notifications`, `/offline`, `/help`, `/support`

- `/notifications` is your in-app alert list.
- `/offline` is the low-signal queue: notes, tasks and records you entered without internet
  are held in your browser as real API calls and replayed when you reconnect. Duplicates
  are refused, so a resend cannot double-apply. It is a bounded queue, not a claim that the
  whole app works offline.
- `/help` and `/support` open a ticket; support staff pick it up, and you can follow its
  status.

### Account — `/profile`, `/settings`

Edit your contact details, preferred language and appearance. `/settings` holds workspace
selection and account actions, including requesting account closure (section 7).

---

## 6. Other workspaces

Available only after an administrator grants the role.

| Workspace | Address | What you do there |
|---|---|---|
| Buyer | `/buyer`, then `/marketplace`, `/orders` | Search produce by crop, quantity, grade and location; send enquiries; track order status and delivery. |
| Equipment Provider | `/provider`, `/provider/maintenance`, `/provider/reviews` | List machines with photos, specifications and day-based rates; accept or decline booking requests; keep maintenance records; read reviews. |
| Agricultural Expert | `/expert`, `/expert/profile` | Answer consultation requests, review uncertain disease photos, interpret soil reports, give advice with sources, schedule field visits and follow-ups. |
| Field Officer | `/field`, `/field/visits`, `/field/observations`, `/field/follow-ups` | Record visits, what was observed on the plot, and follow-up actions for the farmers you are assigned to. |
| FPO / Cooperative Manager | `/cooperative`, `/societies`, `/members`, `/bulk` | Manage society membership and aggregated bulk buying or selling. |
| Transporter | `/transport`, `/fleet`, `/trips` | Keep fleet records and trip status for produce movement. |
| Warehouse Operator | `/storage`, `/facilities`, `/bookings` | Manage storage facilities, cold-storage capacity and bookings. |
| Support Staff | `/support`, `/support/tickets` | Work the ticket queue, answer farmers, escalate what needs an officer. |
| Administrator | `/admin` plus `/admin/users`, `/admin/verifications`, `/admin/marketplace`, `/admin/analytics`, `/admin/ai`, `/admin/audit` | See live platform statistics; grant or revoke workspaces after verification; approve or reject pending role requests with a written reason; remove or restore fraudulent listings; watch AI service health and fallback share; read the security audit trail. Sensitive personal data stays restricted; record editing happens in the administrative backend. |

---

## 7. Your data, privacy and closing the account

- **What is stored:** the details you type at registration, your profile fields, your farms
  and all records you create, uploaded disease photos, your assistant conversations,
  listings, orders and bookings you participate in, notifications, tickets, and device
  readings for devices you registered.
- **Who can see it:** other users see only what a transaction needs. In order records, for
  instance, the API exposes **usernames only** — never email addresses or phone numbers.
- **You control your device data:** readings from a device you registered are visible to
  you; deactivate the device and its telemetry stops being accepted.
- **Correcting data:** edit records directly in the screens. Some financial rows keep their
  history so accounts still reconcile.
- **Closing the account:** Settings → request account closure. The request signs you out,
  marks your profile as pending, and lets you **withdraw** it while it is pending. An
  administrator then decides. On approval your personal identifiers are anonymised;
  business and audit records that must stay attributable are kept without your name —
  deleting them would erase financial history other people rely on. A refusal is recorded
  with the reason, and you can read that decision in the same screen.
- **No advertising, no selling of your data, and no external analytics scripts** are
  embedded in this build.
- **Not yet in this build:** downloadable copy of all your data, and a stated retention
  period per record type. See `privacy-plan.md`, which lists them as open work.

---

## 8. Troubleshooting

| What you see | What it means | What to do |
|---|---|---|
| "vite is not recognized" | You are in the wrong folder, or frontend packages were never installed | `cd frontend` then `npm install`, then `npm run dev` |
| Login fails with a generic message | Wrong username or password | Usernames are case-sensitive; try the reset link |
| "This workspace is not enabled on your account" | The role was never granted, or is pending verification | Ask an administrator; do not register a second account |
| Weather or mandi screen says unavailable | The external service could not be reached, or no key is configured | Retry later; do not treat the gap as zero |
| Disease check says it cannot analyse | No classifier installed, or the photo is unusable | Retake in daylight, fill the frame with the leaf, or ask an expert |
| Assistant reply labelled fallback | AI provider is not configured or failed | The answer still came from verified knowledge entries; ask an expert for high-stakes decisions |
| Device readings stop arriving | Wrong device key, device deactivated, or the node lost Wi-Fi | Check the node's serial log, then **Rotate key** and re-provision |
| "The reading timestamp is in the future" | The node's clock is not synchronised | Let it reach NTP, or send readings without `recorded_at` |
| Reset email never arrives | Local runs print the link in the server window | Ask the operator for the printed link |
| A number looks wrong | Source could not be read | Open the screen again; the app reports unavailable sources instead of filling gaps |

---

## 9. Glossary

| Term | Meaning |
|---|---|
| Plot | A subdivided area of a farm, grown separately. |
| Crop cycle | One sowing to one harvest. |
| Mandi | A regulated agricultural market yard; mandi price is its published rate. |
| Grade | Quality class of produce (e.g. A/B/C) agreed between buyer and seller. |
| FPO | Farmer Producer Organisation — farmers pooling buying and selling. |
| Soil test | Laboratory measurement of N, P, K, pH and other soil properties. |
| Volumetric soil moisture | Share of soil volume that is water, expressed as a percentage. |
| Calibration | Matching a sensor's raw output to a real measured value for your soil. |
| Interlock | A hardware safeguard that prevents a machine starting in an unsafe state. |
| Traceability batch | A recorded lot of produce whose steps can be followed by QR code. |
| Scheme verification date | The date AgriSathi last checked a scheme's official details. |

---

**Related documents:** `user-manual-gu.md` (Gujarati), `../README.md` (setup and running),
`security-plan.md`, `privacy-plan.md`, `FEATURE_STATUS.md` (what is verified and what is not).
