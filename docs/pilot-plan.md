# AgriSathi — pilot plan

A plan for putting this build in front of real farmers and real agricultural officers, with
evidence at the end. It is deliberately **not** a launch plan for a district: the purpose of
a pilot is to find out what breaks when the assumptions in `docs/FEATURE_STATUS.md` meet a
field, a phone network and an impatient person.

Two rules govern the whole document.

1. **Nothing is claimed that this build cannot do.** No payment processing, no government
   identity verification, no submitted subsidy application, no automatic pump control. If a
   pilot participant asks whether AgriSathi can do any of those, the answer is "not yet, and
   here is who does it today".
2. **Every finding is written down whether or not it flatters the project.** A pilot that
   reports only successes has measured nothing.

---

## 1. What the pilot is testing

Not "does the software run" — 1,377 backend tests already answer that. The pilot asks four
questions that no test suite on a laptop can answer:

| Q | Question | Success looks like | Failure tells us |
|---|---|---|---|
| P1 | Can a farmer with a low-cost Android phone and patchy signal complete their own farm records without an interpreter? | a first-time user registers, adds a farm and a crop, and returns the next week unprompted | the flow needs literacy or English; the form asks for something they do not have |
| P2 | Do farmers and officers trust the advice, given how it is labelled? | a farmer acts on a recommendation *or* asks an expert instead, and can say which | the fallback labelling is invisible, so advice is over-trusted |
| P3 | Does the offline queue survive a real outage? | queued mutations replay exactly once after reconnect | duplicates, lost rows, or a user who stopped entering data during the outage |
| P4 | Can the department's own staff operate it? | a field officer logs a visit, an admin approves a role grant, a support officer closes a ticket — without developer help | the admin and field surfaces need training the pilot did not budget |

Choose **one district or one cluster of 3–5 villages**, one crop season, and a fixed cohort.
A pilot that covers a district is a rollout that hasn't failed yet.

---

## 2. Preconditions — do not start until these are true

Blocking, in order:

- [ ] **A named sponsor.** A taluka- or district-level officer who agrees the pilot happens,
      can be reached when it breaks, and signs the closing report. Without one, findings have
      no owner and nothing changes afterwards.
- [ ] **Hosted, HTTPS, backed up.** Follow `docs/deployment-guide.md` §3–§7: PostgreSQL,
      `DEBUG=false`, gunicorn behind nginx, a real certificate, and **one restore actually
      performed and dated**. A demo laptop is not a pilot platform.
- [ ] **Password reset mail really arrives.** The console backend prints the link instead of
      sending it; a farmer who cannot reset a password is a farmer who stops using the app.
      Configure SMTP and send one test reset before day one.
- [ ] **Consent text exists in the four UI languages.** `docs/privacy-plan.md` §2 lists this as
      unimplemented — consent capture is a pilot requirement, not a later feature. Written and
      spoken Gujarati wording, signed off by the sponsor, shown at registration and stored.
- [ ] **A phone number people can call.** One support contact per 25 participants, working
      hours published in-app, and a `support` ticket queue someone actually watches.
- [ ] **Demo data removed.** `seed_demo` and `seed_wave3` rows must not exist in the pilot
      database; farmers will otherwise see another villager's "records".
- [ ] **Field-officer and admin accounts pre-granted** through the verification centre
      (`/admin/verifications`), so no pilot user needs the Django admin at `/django/admin/`.
- [ ] **Weather rows generated on a schedule** (`generate_weather_alerts` from cron), or the
      alerts screens are hidden for the pilot rather than sitting empty.
- [ ] **Devices excluded unless the hardware is bench-tested.** The ESP32 firmware in
      `hardware/firmware/` has never been compiled or flashed. If it is deployed, deploy it as
      an explicit experiment with a lab notebook, not as infrastructure.

Optional but high value: enable the disease classifier (install `torch`, verify the artifact
with `manage.py doctor_disease_model`) so P2 has something to test, or deliberately leave it
off and record the 503 message as the user experience it is.

---

## 3. Participants

Recruit through the sponsor, the FPO, and existing KVK / farmer-cluster meetings — never by
handing out a link.

| Group | Count | Why they are in it |
|---|---|---|
| Farmers (first-time users) | 25–40 | primary signal for P1, P2, P3. Deliberately include 5 who have never used an app beyond WhatsApp, and 5 who use one daily |
| Field officers | 2–3 | visits, observations, follow-ups (`field_operations`) |
| Cooperative / FPO manager | 1 | bulk trading, storage lots |
| Agricultural expert | 1–2 | the consultation queue, and the human who reviews AI answers |
| Support + admin staff | 2 | the ticket queue, verification centre, moderation |
| Range: equipment provider and buyer | 3 + 3 | marketplace and rental loop end to end |

Sample size honesty: 25–40 farmers is enough to find usability failures and far too small to
measure a yield or income effect. Do not write a number like "12% improvement" in the report
from a cohort this size; the pilot's output is *what to fix*, not a statistic.

Collect demographics at enrolment (age band, language, phone type, data plan, prior app use)
because P1's finding is usually "it worked for the people who already could use an app".

---

## 4. Data governance for the pilot

- **Minimum fields.** Only ask for what a feature uses. No Aadhaar, no land-record number, no
  government ID — AgriSathi accounts are *not* verified farmer identities and the registration
  screen says so.
- **Written + spoken consent** in the participant's language, covering: what is stored, who can
  read it (which workspaces), that a department officer will see aggregate statistics, how to
  withdraw, and what deletion does.
- **Deletion path exists** (`auth/account/deletion-request/` + the admin decision endpoint).
  **Personal-data export does not exist yet** — that is a known DPDP portability gap
  (`docs/privacy-plan.md`); commit to producing exports manually for participants who ask, and
  record every request.
- **Retention:** decide before day one (a 12-month default is proposed in
  `docs/privacy-plan.md` §8; nothing enforces it yet). Write the decision down, do not leave it
  implicit.
- **Aggregate reporting only** to the sponsor: counts, not named individuals, not phone numbers.
- **Photos of farms and crops are personal data.** `MEDIA_ROOT` is local disk served by nginx;
  keep it on the same access-controlled machine for the pilot.
- **Breach plan.** One page: who is told, within how many hours, who disables accounts. Fill in
  names before launch, not during an incident.

---

## 5. Timeline (one season, ~14 weeks)

| Weeks | Phase | What happens | Deliverable |
|---|---|---|---|
| −2 → 0 | Preparation | hosting, SMTP, consent, accounts, baseline training session at the village meeting (in Gujarati, on their own phones) | signed preconditions list §2 |
| 1–2 | Guided use | every participant does farm → crop → task → soil/weather once, with a facilitator watching and not helping unless they are stuck for 90 seconds | session notes, drop-off list |
| 3–8 | Unassisted use | weekly check-ins; officers log visits; experts answer consultations; support closes tickets | usage counts from `/admin/analytics`, ticket backlog |
| 9 | Interruption test | planned: drop a participant's connectivity for a day and watch the offline queue replay (P3); unplanned outages counted separately | replay evidence: batch id, `applied` vs failed per mutation |
| 10–12 | Role loops | marketplace order and equipment booking completed with real counterparties; one traceability lot printed and scanned by someone outside the project | order/booking/lot records, not screenshots of attempts |
| 13 | Interviews | 10 farmers, all officers, both semi-structured; task-completion re-test on the three hardest flows | verbatim quotes, failures |
| 14 | Report | findings, defect list with owners, go / no-go | `docs/pilot-report.md` (new, after the pilot — not written in advance) |

Weekly rhythm during 1–12: a 15-minute call with the facilitator, a ticket queue review, and a
running "things that broke" log. The log matters more than the dashboards.

---

## 6. Metrics, with the number to beat stated in advance

Tracked from real rows (the admin analytics page and the audit endpoints), not from opinions.

| Metric | How measured | Pilot target |
|---|---|---|
| Activation | participants who saved a farm and a crop in week 1 | ≥80% of enrolled |
| Week-4 retention | still logging in and adding at least one record | ≥50% of enrolled |
| Records per active farmer | farms + crops + tasks + soil + finance rows / active accounts | reported, no target — a low number is a finding, not a failure |
| Consultation response time | `ConsultationRequest` claim → response latency | median < 48 h |
| Ticket resolution | `support.Ticket` open → closed | median < 72 h, nothing older than 14 days at close |
| Offline replay correctness | `SyncBatch` / `SyncMutation` outcomes | 100% applied exactly once; every duplicate logged as a defect |
| Assistant honesty in practice | `assistant.Message` `mode` split + participants' belief | the fallback share is *reported*, and interviewees can state which answers were AI and which were knowledge-base |
| Crop/disease advice trust | interview: "what would you do with this?" | every participant can name the next step, including asking an expert |
| Device ingestion (if attempted) | `SensorReading` rows with `source="device"` (a node registered in `real` mode stores `source="device"`, labelled "Real device") whose values are plausible for the field | rows exist, or the firmware is documented as not working — both acceptable, silence is not |
| Admin operation | a role grant approved and a ticket closed by staff without developer help | both, by week 8 |
| Language coverage | completed sessions in Gujarati only | ≥60% of participants never switch to English |

Two things that are explicitly **not** measured, because this build cannot support them:
income or yield change, and anything to do with money movement (no payment processing exists).

---

## 7. What "success" means, and what stops the pilot

**Success** = a written report where a named department officer agrees to fund the fixes, the
defect list has owners, and at least 60% of participants can use their own records unaided in
week 13. It is not "nobody complained".

**Stop conditions** — any one of these pauses the pilot immediately:

- any access to another person's records (test it before launch with two real accounts, and
  stop if it happens in the field)
- lost or duplicated data with no explanation
- participants cannot withdraw their data after asking
- a farmer acts on advice and is harmed, or the app is mistaken for an official subsidy channel
- the support phone number goes unanswered for more than two working days

Each stop condition has the same recovery: fix, document, restart the affected week — not
"hope it was a one-off".

---

## 8. After the pilot: three possible reports

| Outcome | Next step |
|---|---|
| Works for real users, findings are small | harden the B→A rows of `docs/FEATURE_STATUS.md` (weather reconciliation, reset mail, backups), then propose a second, larger block |
| Works technically, fails in the field | redesign the interface and the enrolment process before writing a line of code; more features will not fix a usability failure |
| Not trusted, or not maintained by staff | do not scale. Report why, loudly. A negative pilot result is the most valuable deliverable a student project can hand a department |

Either way, the closing report includes: the defect list with owners, the real metrics table,
participant quotes, every integration that was *not* connected, and the cost of running it for
a year (hosting, one part-time support person, data plan subsidies).

## 9. Related documents

`docs/FEATURE_STATUS.md` · `docs/deployment-guide.md` · `docs/privacy-plan.md` ·
`docs/security-plan.md` · `docs/user-manual-en.md` / `docs/user-manual-gu.md` (hand the
Gujarati manual to participants — it is written for them, not for the assessor) ·
`docs/api-documentation.md` · `hardware/README.md`
