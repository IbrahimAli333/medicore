# Hospital Platform — Frontend UX Handoff

A handoff for the next engineer (or LLM agent) picking up the **MediCore** frontend. The goal of this document is not to enumerate every file — `git ls-files` does that — but to explain **why the UX looks and behaves the way it does**, so future work stays coherent with the hospital-software register the rest of the app already speaks.

Read this before redesigning anything. Most of the choices below were made for safety, not aesthetics.

---

## 0. Scope

This document covers the frontend at `frontend/`. Codex owns backend integration in `backend/app/` (FastAPI) and most of the data-fetching layer (`src/lib/api/*` axios calls + `src/lib/hooks/use-*` TanStack Query wrappers). The UX layer described below is intended to survive backend churn — most page bodies read from typed hooks and render mocked fixtures when the API isn't ready.

Modules **explicitly out of scope** (don't touch unless asked):

- Telemedicine, external patient portal, public chatbot, and realtime voice assistant surfaces

Modules **shipped since the original handoff** (have their own sections below):

- `/pharmacy` — verification + dispensing + MAR + warnings (§34)
- `/imaging` — radiology worklist + reporting + critical findings (§35)
- Workforce / role-registry / scoped access — admin surfaces (§36)
- Multilingual UX (en / az / ru) — runs across every module (§37)
- Capability gating + forbidden state — single primitive for hide-and-deny (§38)
- `/inventory` — supply chain dashboard + catalog + stock + purchase orders (§39)
- Notifications + activity feed — topbar center, critical banner, workspace, patient activity (§40)
- `/analytics` — operational analytics command center (§41)
- `/inpatient` — stasionar dashboard + bed board + admission workflows (§42)
- Operating architecture / department depots — central database stock-location model (§43)
- `/ai-assistant` — internal AI draft/suggestion foundation (§47)

---

## 1. Design philosophy

> **"Make the next correct action obvious and the next dangerous action expensive."**

Everything in this codebase descends from that line. Concretely:

1. **Density over decoration.** A receptionist scanning the visit queue or a tech entering 6 lab values per minute does not need generous whitespace. Tables run at 32–40px row height, mono fonts on identifiers, tabular numerals for amounts and vitals.
2. **One screen per task.** Each page is built around a single primary verb — register, check in, book, adjudicate, verify. Auxiliary verbs live in row-action kebabs, not in the page header.
3. **No silent destructive actions.** Cancel, void, refund, discharge, suspend, terminate, deactivate, deny — every one of them opens a confirm dialog with context. The most damaging actions (delete department, terminate staff) demand the user type the name.
4. **No flashy consumer UI.** No gradients-as-decoration, no oversized hero text, no glassmorphism. The "wow" budget is spent on the lifecycle stepper, the patient banner, and the critical-result banner — all of which are functional, not ornamental.
5. **The backend is the source of truth.** UI permission gating with `hasCapability` is for *hiding affordances*, never enforcing access. The same goes for inline validation — we surface friendly errors before submit but always re-render server errors as authoritative.

---

## 2. Enterprise UX principles used


| Principle                                 | Where you'll see it                                                                                                                       |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Information density                       | All list pages (`/patients`, `/staff`, `/departments`, `/laboratory/orders`, `/billing/invoices`, `/insurance/claims`, `/visits`)         |
| Deep-linkable state                       | `useUrlState` — filters, sort, status are in the URL. Bookmark, share, refresh — all stable.                                              |
| Optimistic UX with rollback               | Suspend / archive / status transitions in Staff + Departments + Visits use optimistic state + `toastWithUndo`                             |
| Confirm proportional to consequence       | `ConfirmDialog` for reversible, `ReasonDialog` for void/cancel, `RefundDialog` for amounts, `TypedConfirmDialog` for irreversible deletes |
| Color is supplemental, never load-bearing | Every flag/status carries an icon + text alongside color (see §11)                                                                        |
| Keyboard-first                            | `useKeyboardShortcut` hook; every list has `/` search, `N` new, `Esc` clear selection; result entry is fully keyboard-drivable            |
| Cross-link freely                         | Patient → appointments → check-in → visit → claim → invoice all stitched (see §17)                                                        |
| Sticky reference info                     | Patient banner, filter bars, table headers — when you scroll, the thing you needed to remember stays visible                              |


---

## 3. Why dense layouts were chosen

A reception desk during morning rush handles 60–100 patients in 3 hours. A lab tech runs 200+ panels per shift. A billing officer might post 30 adjudications per day. The UX overhead per row matters more than per row aesthetics.

Concretely:

- **Tables default to `density="comfortable"`** but every list page exposes a `<DensityToggle>` and persists the choice to `localStorage`. Billing invoices and lab orders default to `compact` since power users live in them.
- **Avatar size scales** with context — 20px on combobox previews, 28px in table rows, 36px in the banner, 80px on profile pages. No 64px avatars in tables.
- **Mono on identifiers** (MRN, claim #, accession #, order #) is non-negotiable. Identifiers get scanned visually; mono helps disambiguate `O`/`0` and `l`/`1`.
- **Tabular numerals on amounts, vitals, and IDs** — `tabular-nums` Tailwind utility everywhere. Currency right-aligned. Vitals show 2-digit precision uniformly.

---

## 4. Keyboard-first workflows


| Shortcut      | Where                                  | What                        |
| ------------- | -------------------------------------- | --------------------------- |
| `/`           | Every list page                        | Focus the search input      |
| `N`           | List pages with a primary "new" action | Open create / route to /new |
| `Esc`         | Tables with selection                  | Clear selection             |
| `Enter`       | Focused row                            | Open the row                |
| `x` / `Space` | Focused row in selectable table        | Toggle selection            |
| `⌘+Enter`     | Multi-step forms (`MultiStepForm`)     | Advance / submit            |
| `⌘+S`         | `ResultEntry` (lab)                    | Save draft                  |
| `⌘+⏎`         | `ResultEntry` (lab)                    | Verify & release            |
| `Enter`       | `ResultEntry` row                      | Move to next analyte        |
| `Shift+Enter` | `ResultEntry` row                      | Move to previous analyte    |
| `Esc`         | `ResultEntry` row                      | Clear current value         |


Implementation: `src/lib/hooks/use-keyboard-shortcut.ts`. The hook ignores typing targets by default, so `N` on the patient list doesn't fire while the user is inside the search input. The same hook is reused in multi-step forms and the result entry table.

Rule of thumb: **any action a power user does more than 20 times a day should have a shortcut hinted next to the affordance.** See the hint strip below `FilterBar`s on `/patients`, `/staff`, `/laboratory/orders` for the pattern.

---

## 5. Sticky filter / header patterns

Sticky behaviors used (intentionally limited so the page doesn't feel like a frozen mess):

- **Topbar**: sticky always (`top-0` in `DashboardLayout`)
- **Patient banner**: sticky on the check-in page only (sticky is opt-in via the `sticky` prop) — elsewhere it scrolls because the rest of the page is already short
- **FilterBar**: `sticky top-14` (sits under the topbar) on every list page. Backed by `backdrop-blur` so content underneath ghosts through
- **DataTable header**: opt-in via `stickyHeader` — enabled on long-scroll lists (invoices, claims, lab orders). Light pages skip it
- **MultiStepForm footer**: sticky `bottom-0` so the Back/Continue buttons are always one tap away even mid-form
- **BulkActionBar**: floats above the page when ≥1 row is selected, rounded pill on the lower edge — disappears when nothing is selected

What's intentionally **not** sticky:

- PageHeader (would consume vertical real estate on tight pages)
- Stats / KPI strips
- Active filter chips (they live just below the FilterBar where stickiness would create a "wall" of sticky elements)

---

## 6. Lifecycle workflow architecture

The patient lifecycle is the spine of the operational UI:

```
Register → Insurance → Appointment → Check-in → Visit → Discharge
```

This is materialized in `src/lib/utils/patient.ts::deriveLifecycle()` and rendered by `<PatientLifecycleStepper>`. Every relevant page (`/patients/[id]`, `/appointments/[id]`, `/reception/check-in`) computes the same lifecycle from `(patient, appointments, visits)` and surfaces:

- A horizontal stepper with completed / current / future visualizations
- A **context-aware "Next" CTA** derived from the current stage:
  - `insurance` → "Add insurance" → `/patients/[id]?tab=billing`
  - `appointment` → "Schedule appointment" → `/appointments/new?patientId=`
  - `checked_in` → "Send to provider" → `/visits?patientId=`
  - `in_visit` → "Open encounter"
  - `discharged` → "Schedule follow-up"

The appointment detail page overrides the Next CTA with `Check in` when the appointment is in a check-in-eligible state — context wins over stage default.

**Why this matters:** receptionists don't think in CRUD verbs, they think "what does this patient need next?" The stepper externalizes that mental model so the answer is always visible.

The check-in flow (`/reception/check-in`) follows the same lifecycle reasoning but in a 4-step wizard: Identity → Insurance → Intake → Send. Walk-ins (no appointment) get a department picker in the intake step because the visits API requires a department.

---

## 7. Patient-safety decisions

These are not preferences. Touch them only if you have a clinical reason.

1. **DOB read-back is a hard gate.** The check-in flow's identity step blocks Continue until the typed DOB matches the chart. A mismatch shows a destructive-bordered banner. Wrong-patient errors are the #1 source of incident reports at every hospital I've worked with — this is cheap insurance.
2. **Allergies are always visible.** `<PatientBanner>` renders the allergy chip on every breakpoint (mobile included), with an `AlertTriangle` icon, ALLERGY label, and bold weight. `NKDA` (no known drug allergies) is rendered as an explicit chip so absence is observable, not assumed.
3. **Critical lab values block verification.** `<ResultEntry>` hard-disables Verify & release until every critical result has an acknowledgement on file. The button's `title` explains why. This mirrors CAP/CLIA expectations.
4. **Critical-value acknowledgement requires a read-back.** `<CriticalAcknowledgeDialog>` captures *who was notified* (required) + *read-back notes* (optional). Pre-fills with the ordering provider so the receptionist doesn't have to retype.
5. **Discharge requires confirmation.** Visit `/visits/[id]` Discharge button opens a `ConfirmDialog` warning about outstanding orders. Discharge is reversible at the DB level but workflow-irreversible in practice.

---

## 8. Critical-result safety handling

`src/components/laboratory/lab-badges.tsx::ResultFlagChip` is the single source of truth for how a value is visualized. The flag system is designed so **every variant carries three independent signals** — color, icon, and text — and remains legible if any one of them fails.


| Flag            | Icon | Short  | Color       | Extra                           |
| --------------- | ---- | ------ | ----------- | ------------------------------- |
| `normal`        | —    | `—`    | muted text  | (no chip; collapses to em dash) |
| `low`           | ↓    | `L`    | warning     | bordered chip                   |
| `high`          | ↑    | `H`    | warning     | bordered chip                   |
| `critical_low`  | ⚠    | `↓!`   | destructive | **ring border**, **bold**       |
| `critical_high` | ⚠    | `↑!`   | destructive | **ring border**, **bold**       |
| `abnormal`      | ⚠    | `ABN`  | warning     | bordered chip                   |
| `pending`       | ⌛    | `PEND` | muted       | dashed                          |


The critical variants also trigger:

- An `aria-live="polite"` announcement when a value is typed into ResultEntry (e.g. *"Potassium 6.8 mmol/L flagged critical high"*)
- The Verify & release button getting hard-disabled
- A destructive-bordered banner above the table listing every unacknowledged critical value with per-row Acknowledge buttons
- A red-tinted row background in the entry table

This means a colorblind user, a printed PDF, a screen reader, and a glance from across the room all surface the criticality independently.

---

## 9. Billing / insurance workflow logic

The billing module (`/billing`) and the insurance module (`/insurance`) are two views into the same data: claims **are** the invoice ledger. The split is deliberate:

- `**/insurance`** — operational: payer verification, eligibility, claim status, denials, adjudication breakdown. This is what the billing/insurance officer lives in.
- `**/billing**` — financial: outstanding A/R, collection rate, denial rate, recent invoices, patient balance. This is what a CFO or revenue-cycle lead opens in the morning.

Both pages read from the same `useInsuranceDashboard()`. `/billing` also adds `useBillingInvoices()` for the line-item invoice ledger (Codex implemented). The pages **cross-link** in both directions: `/billing` has "Invoices & claims" pointing to `/insurance/claims`; `/insurance/claims/[id]` links to the visit and appointment that generated it.

Adjudication semantics (`<AdjudicationDialog>`):

- Approve / Partially approve / Deny are three states with **different data shapes**: approve/partial captures allowed/paid/deductible/copay/coinsurance; deny captures a required reason.
- A live "posting preview" row computes payer-pays + patient-owes + adjustment + outstanding as the user types so they can see the math before submitting.
- Paid > Allowed is validated client-side.
- Verify hard-disables until valid.

Void / Refund / Reopen are three distinct destructive flows:

- **Void invoice / payment** → `<ReasonDialog>` (text reason required, audited)
- **Refund payment** → `<RefundDialog>` (amount input bounded by `payment.amount − refundedAmount`, optional notes)
- **Reopen adjudicated claim** → `<ConfirmDialog destructive>` (transitions back to `submitted`)

---

## 10. LIS workflow reasoning

The lab module mirrors the **HL7 ORM/ORU** mental model:

- **Order** = ORM (the request, with a panel of analytes)
- **Specimen** = the physical sample collected to satisfy the order
- **Result** = ORU (one row per analyte)

The order lifecycle is `requested → collected → in_lab → processing → result_pending → resulted` (with `cancelled` short-circuiting at any point). The specimen lifecycle runs parallel: `ordered → collected → in_transit → received → processing → stored`.

The `/laboratory/orders/[id]` page renders both in the natural reading order:

1. Patient banner (always know who you're working on)
2. Critical banner (if applicable — never miss this)
3. Specimen timeline (where is the sample?)
4. Result entry table (what are the numbers?)
5. Order context sidebar (who ordered it, when, why)
6. Patient lab history (has this patient run this panel before?)

Result entry is keyboard-heavy because techs enter 6–12 values per panel and shouldn't have to mouse between rows. See §4.

Auto-flagging is implemented in `src/lib/mock/laboratory.ts::flagFromValue(test, value)`. When the backend takes over, this function should move to `src/lib/utils/laboratory.ts` and stay client-side too — instant feedback is more important than a server round-trip.

Pagination contract: laboratory list calls must respect the backend shared limit maximum of 200. `src/lib/api/laboratory.ts` owns `LAB_LIST_DEFAULT_LIMIT=50`, `LAB_WORKLIST_LIMIT=100`, `LAB_LIST_MAX_LIMIT=200`, and clamps page/pageSize before sending query params. The `/laboratory` dashboard and `/laboratory/orders` worklist use the 100-row worklist fetch; catalog selectors may use the 200 maximum. Do not reintroduce 500-row fetches for dashboard or worklist counts; use the laboratory dashboard endpoint for KPIs.

Validation after the limit fix: `npm run typecheck`, `npm run build`, admin and lab-technician API smokes for `/api/v1/laboratory/dashboard`, `/api/v1/laboratory/orders?limit=100`, `/api/v1/laboratory/catalog?limit=200`, and frontend route smokes for `/laboratory` plus `/laboratory/orders` on the running local app.

---

## 11. Color accessibility strategy

The dark theme is designed with WCAG AA contrast in mind on the primary surfaces. More importantly, **no decision in the UI depends on color alone**.


| Class of indicator | How it disambiguates beyond color                                     |
| ------------------ | --------------------------------------------------------------------- |
| Lab result flag    | Icon (↑/↓/⚠) + short text (`H`/`L`/`↑!`) + bold ring on critical      |
| Bed occupancy      | Numeric percentage + `%` label + bar width, color is the third signal |
| Status badges      | Text label always present (never color-only chips)                    |
| Appointment status | Text + color, never a bare colored dot                                |
| Visit acuity       | "ESI 3 · Urgent" with full label + numeric level                      |
| Critical banner    | Border weight 2× normal, alert triangle, "CRITICAL" caps + bold       |
| Shift status       | Pulsing dot + text label ("On duty" not just a green circle)          |


If you build a new indicator, **add a non-color signal**. The pattern is: color + icon + text + (for critical) weight/border treatment.

---

## 12. Confirm-dialog strategy

Four levels of friction, picked based on reversibility and consequence:


| Component                           | When                                                                                                |
| ----------------------------------- | --------------------------------------------------------------------------------------------------- |
| (no confirm)                        | Reversible, low-cost actions: edit a field, change a filter                                         |
| `<ConfirmDialog>`                   | Reversible but inconvenient: archive department, cancel appointment, discharge visit, suspend staff |
| `<ConfirmDialog>` + `toastWithUndo` | Bulk reversible actions: bulk archive, bulk suspend (user can undo from the toast)                  |
| `<ReasonDialog>`                    | Void / cancel with audit requirement: void invoice, void payment                                    |
| `<RefundDialog>`                    | Captures an amount + reason: refund a payment                                                       |
| `<CriticalAcknowledgeDialog>`       | Captures a person notified + read-back notes: critical lab value                                    |
| `<TypedConfirmDialog>`              | Irreversible: delete department, terminate staff member                                             |
| `<AdjudicationDialog>`              | Multi-field financial entry: approve/partial/deny claim                                             |


**Anti-pattern to avoid:** `window.prompt()` and `window.confirm()`. We eliminated all of them — they look unprofessional, can't be styled, can't be tested, and break the dark theme. If you need an input from the user, build a dialog.

---

## 13. Empty / loading / error state strategy

Every list page has **three distinct empty states**:

1. **Initial loading** → `Skeleton` rows matching the table shape (not a spinner)
2. **Empty because the data is empty** → `EmptyState` with primary CTA to create the thing ("Register first patient", "Create first claim")
3. **Empty because filters are too narrow** → `EmptyState` with secondary CTA to clear filters

The third is the one most apps get wrong. We detect it via `chips.some(Boolean)` — if any active filter chip is rendered, the empty state offers "Clear filters" instead of "Create new".

Errors:

- Query-level errors → `<ErrorState>` with `onRetry`
- Mutation errors → `toastError(label, detail, { retry })` — a retry button is included when meaningful
- Hard 404s (e.g. unknown patient/order id) → in-page `ErrorState` with breadcrumb back-link, **not** Next.js' default 404 page (it loses the app shell)

Loading skeletons match the actual column structure of the table (mixed widths) so they look like rows-being-fetched, not a stripe of bricks.

---

## 14. Table / filter architecture

The single source for tabular data is `src/components/shared/data-table.tsx`. Capabilities (all opt-in):

- Column-level sort via `sortAccessor`
- Row selection with header indeterminate
- Density (`comfortable` | `compact`)
- Sticky header
- Page-size selector
- Skeleton loading matching column count
- Error state with retry
- Responsive columns via `responsive: "sm" | "md" | "lg"`
- Keyboard nav (rows are focusable; Enter opens, x/Space toggles select)

Filtering uses two cooperating pieces:

- `<FilterBar>` — presentational: search input + facet selects + reset
- `useUrlState(defaults)` — URL-synced filter state, omits defaults to keep the URL clean

Active filters are surfaced in a chip strip via `<ActiveFilterChips>` between the FilterBar and the table. Each chip clears just itself; "Clear all" appears when ≥2 chips are active.

**Convention:** the FilterBar is sticky on list pages with >25 rows. ActiveFilterChips are not sticky (they would form a wall of stuck UI).

---

## 15. Row-action strategy

Every list row that has more than one possible action uses `<RowActions>` — a kebab dropdown — not inline buttons. Reasoning:

- 4–5 inline buttons per row at 32px height creates visual noise that drowns the data
- Inline buttons fight for the eye against the row's own content (patient name, value, status)
- A kebab is a known affordance in enterprise software (Salesforce, Linear, Datadog)
- The kebab is keyboard-accessible via Radix's dropdown primitive

Status-aware action lists are the norm:

- A `pending` claim shows Submit
- A `submitted` claim shows Approve / Partial / Deny
- An adjudicated claim shows Reopen
- A `resulted` lab order shows only Open
- A `requested` lab order shows Mark collected
- A `collected` lab order shows Receive in lab

Don't render an action the user can't take in the current state.

---

## 16. Navigation philosophy

`src/lib/constants/navigation.ts` is the single source for the sidebar. Items are grouped semantically (Overview / Clinical / Organization / Ancillary / Revenue / Administration), each with:

- `roles` filter (legacy) and `capability` filter (preferred)
- Optional `badge` (e.g. "Soon" for placeholder modules)
- Icon from `lucide-react`

The sidebar is data-driven through `filterNavForRole()`. Don't hardcode sidebar items in components — add them to the registry.

**Two grouping rules:**

1. Operational > clinical > revenue > admin (top to bottom = frequency of use)
2. Group labels are not nav targets — clicking a group label does nothing. Don't make them links.

Routes live in `src/config/routes.ts`. Use the typed object, never raw strings. A future rename is one place, not 40.

---

## 17. Operational dashboard design

Dashboards are not analytics screens — they're **action launchers**. Every dashboard in this codebase follows the same shape:

1. **Page header** with 1–2 primary actions (New patient, New order, etc.)
2. **Urgent action surface** (only if relevant): critical lab results banner, awaiting check-in stat, etc.
3. **KPI strip** — 3–5 cards, dense, with hints showing direction
4. **Pipeline / breakdown bar** — visual distribution of work-in-progress
5. **Recent activity list** — last N rows of the primary entity with quick-open links

This shape is in:

- `/dashboard` (top-of-app)
- `/laboratory`
- `/billing`
- `/insurance`
- `/inventory`
- `/inpatient`
- `/visits` (variant: tabs replace the recent list)

KPI cards always show the value as the headline. Delta arrows are *advisory* — green/red signal direction, but the value tells the story.

---

## 18. Cross-linking strategy between modules

Hospitals are heavily cross-referential. Every chart leads to encounters, every encounter generates lab orders and claims, every claim has a patient and a visit. We mirror this in the UI:

- **Patient detail** → tabs link to Appointments, Encounters; row actions deep-link to /appointments/new with patientId
- **Appointment detail** → Patient banner with Chart button; Check-in routes to /reception/check-in?appointmentId
- **Visit detail** → links to patient chart; appointment context if originated from one
- **Inpatient admission detail** → patient/ward/bed context, movement timeline, care team, task/vital rows, medication queue, and supply-consumption actions
- **Lab order detail** → patient banner + Open chart; encounter link; patient lab history strip at the bottom
- **Claim detail** → links to the originating appointment AND visit; patient context in header
- **Invoice detail** → claim # links to /insurance/claims/[id]; patient context
- **Inventory stock detail** → lot/batch history with department/vendor/reference context; purchase receiving and pharmacy dispense movements link through backend references
- **Inpatient supply use** → admission-linked inventory consumption references the ward/depot location and patient context

The rule: **if the row has an id, it should be a link.** No bare ID strings.

---

## 19. Mobile responsiveness decisions

The product is desktop-first because hospitals are desktop-first. Mobile is supported but with explicit downgrades:

- **Sidebar** collapses behind a hamburger in a `Sheet` below `lg`
- **Table columns** drop progressively: `responsive: "sm"` hides under sm, `md` under md, `lg` under lg. Always keep the identifier + status + actions columns
- **PatientBanner** keeps the allergy chip on all breakpoints (safety-critical) but drops NKDA + insurance below md
- **MultiStepForm** stepper becomes scroll-horizontal under md instead of wrapping
- **FilterBar** stacks vertically: search on top, facets below

Things explicitly **not optimized for mobile**:

- Lab `ResultEntry` table (would need a separate vertical layout — not worth the duplication until requested)
- `WeekView` calendar (degrades but isn't redesigned)
- Bulk select on tables (mobile uses tap-to-open)

---

## 20. Badge / status system

Every domain has its own status badge family, all using the shared `<Badge>` primitive variants (`default | secondary | muted | warning | success | destructive | outline`):


| Domain      | Component                                                                                     | File                                                         |
| ----------- | --------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| Patient     | `PatientStatusBadge`                                                                          | `components/patients/patient-status-badge.tsx`               |
| Department  | `DepartmentStatusBadge`                                                                       | `components/departments/department-status-badge.tsx`         |
| Staff       | `StaffStatusBadge` + `ShiftStatusBadge`                                                       | `components/staff/`                                          |
| User role   | `RoleBadge`                                                                                   | `components/users/role-badge.tsx`                            |
| Appointment | `AppointmentStatusBadge` + `AppointmentTypeBadge`                                             | `components/appointments/`                                   |
| Visit       | `VisitStatusBadge` + `AcuityBadge`                                                            | `components/visits/`                                         |
| Insurance   | `ClaimStatusBadge`, `PolicyStatusBadge`, `EligibilityStatusBadge`, `AuthorizationStatusBadge` | `components/insurance/claim-status-badge.tsx` (multi-export) |
| Billing     | `InvoiceStatusBadge` + `PaymentStatusBadge`                                                   | `components/billing/billing-status-badge.tsx`                |
| Lab         | `LabOrderStatusBadge`, `LabPriorityBadge`, `ResultFlagChip`, `VerificationDot`                | `components/laboratory/lab-badges.tsx`                       |
| Generic     | `StatusDot` (pulsing capable)                                                                 | `components/shared/status-dot.tsx`                           |


Adding a new status badge: keep the variant map + label map at the top of the file, name the component `<XxxStatusBadge>`, and ensure every variant has a textual label. Don't introduce raw colored circles.

---

## 21. Typography / token usage

Design tokens live in `src/app/globals.css` as HSL CSS variables. Tailwind reads them via `tailwind.config.ts`. The token names are:

```
--background, --foreground
--surface, --surface-elevated, --surface-sunken
--card, --card-foreground
--popover, --popover-foreground
--primary, --primary-foreground
--secondary, --secondary-foreground
--muted, --muted-foreground
--accent, --accent-foreground
--destructive, --destructive-foreground
--success, --success-foreground
--warning, --warning-foreground
--border, --input, --ring
--radius
--font-sans, --font-mono
```

Typography:

- **Inter** for sans (variable, body, headers)
- **JetBrains Mono** for mono (MRNs, accession #s, currency, IDs)
- Tabular numerals via Tailwind `tabular-nums` utility on every numeric cell
- Text scale: page title `text-2xl font-semibold`, card title `text-base font-semibold`, body `text-sm`, helper `text-xs`, meta `text-[10px] uppercase tracking-widest text-muted-foreground`

**Don't introduce new colors at hex values.** If a new semantic color is needed (e.g. "info" blue), add it to `globals.css` and `tailwind.config.ts` as a token so dark/light parity is preserved.

---

## 22. Reusable UI primitives

Located in `src/components/ui/` (shadcn-style, Radix-backed). Treat these as the design system:


| Primitive                       | File                                                                            |
| ------------------------------- | ------------------------------------------------------------------------------- |
| Button                          | `button.tsx` (note: `asChild` is critical — see §27)                            |
| Input / Textarea / Label        | `input.tsx`, `textarea.tsx`, `label.tsx`                                        |
| Card + Header/Content/Footer    | `card.tsx`                                                                      |
| Badge                           | `badge.tsx`                                                                     |
| Avatar                          | `avatar.tsx`                                                                    |
| Dialog                          | `dialog.tsx`                                                                    |
| Sheet (slide-over)              | `sheet.tsx`                                                                     |
| Dropdown menu                   | `dropdown-menu.tsx`                                                             |
| Select                          | `select.tsx`                                                                    |
| Tabs                            | `tabs.tsx`                                                                      |
| Table                           | `table.tsx` (cell primitives only — see `shared/data-table` for the full table) |
| Checkbox                        | `checkbox.tsx`                                                                  |
| Separator                       | `separator.tsx`                                                                 |
| Skeleton                        | `skeleton.tsx`                                                                  |
| FormField (label+control+error) | `form-field.tsx`                                                                |


And under `src/components/shared/`:


| Shared component                           | What it solves                                                             |
| ------------------------------------------ | -------------------------------------------------------------------------- |
| `<DataTable>`                              | The one table — sort, select, density, sticky, skeleton, error, pagination |
| `<FilterBar>`                              | Search + facet selects + reset, sticky-capable                             |
| `<ActiveFilterChips>`                      | Chip strip beneath FilterBar                                               |
| `<RowActions>`                             | Kebab dropdown for status-aware row actions                                |
| `<BulkActionBar>`                          | Floating selection-aware action bar                                        |
| `<EmptyState>` / `<ErrorState>`            | Standardized non-happy paths                                               |
| `<ConfirmDialog>`                          | Reversible-action confirm                                                  |
| `<TypedConfirmDialog>`                     | Irreversible-action confirm with typed name                                |
| `<MultiStepForm>` + `<Stepper>` + `<Step>` | Multi-section forms                                                        |
| `<PageHeader>` / `<Breadcrumbs>`           | Page chrome                                                                |
| `<DensityToggle>`                          | Table density segmented control                                            |
| `<QuickFilterPills>`                       | Tab-like saved-view pills                                                  |
| `<StatusDot>`                              | Generic status dot with pulse option                                       |
| `<ComingSoon>`                             | Placeholder for un-shipped modules                                         |


---

## 23. Important frontend files / components

The hot spots — touch these and you affect every page.

### Foundation

- `src/app/layout.tsx` — root layout, providers, fonts, toaster
- `src/app/(dashboard)/layout.tsx` — authenticated shell (sidebar + topbar)
- `src/app/globals.css` — design tokens
- `src/config/routes.ts` — route map
- `src/config/site.ts` — branding
- `src/config/env.ts` — typed env access

### Layout shell

- `src/components/layout/sidebar.tsx`
- `src/components/layout/topbar.tsx`
- `src/components/layout/hospital-switcher.tsx`
- `src/components/layout/user-menu.tsx`
- `src/components/layout/breadcrumbs.tsx`
- `src/components/layout/logo.tsx`

### Patient lifecycle spine

- `src/lib/utils/patient.ts` — `deriveLifecycle()`, `deriveAge()`, `patientDisplayName()`, `humanize()`
- `src/components/patients/patient-banner.tsx` — Epic-style sticky banner
- `src/components/patients/patient-lifecycle-stepper.tsx`
- `src/components/patients/patient-search-combobox.tsx`
- `src/components/patients/patient-registration-flow.tsx`
- `src/components/patients/registration-success.tsx`
- `src/components/visits/check-in-flow.tsx`

### Critical safety pieces

- `src/components/laboratory/lab-badges.tsx::ResultFlagChip` — color-safe flag
- `src/components/laboratory/result-entry.tsx` — keyboard-heavy entry
- `src/components/laboratory/critical-acknowledge-dialog.tsx`
- `src/components/insurance/adjudication-dialog.tsx`
- `src/components/billing/reason-dialog.tsx` + `refund-dialog.tsx`

### Hooks worth knowing

- `src/lib/hooks/use-url-state.ts` — URL-synced filter state
- `src/lib/hooks/use-keyboard-shortcut.ts`
- `src/lib/hooks/use-form-draft.ts` — RHF draft autosave with selectable local/session/memory/none storage
- `src/lib/hooks/use-debounce.ts`
- `src/lib/hooks/use-local-storage.ts`
- `src/lib/hooks/use-pagination.ts`
- `src/lib/hooks/use-auth.ts` + `src/store/auth-store.ts`
- `src/store/hospital-store.ts` — active tenant
- `src/store/ui-store.ts`

### Utility patterns

- `src/lib/utils/cn.ts` — class-name merge
- `src/lib/utils/format.ts` — formatDate/Time/Relative, formatCurrency, formatPhone, initials
- `src/lib/utils/patient.ts` — patient-domain helpers
- `src/lib/utils/toast.ts` — `toastSaved`, `toastError(retry)`, `toastWithUndo`

---

## 24. Hooks / query structure

Convention: every domain has a `lib/api/<domain>.ts` (axios) and a `lib/hooks/use-<domain>.ts` (TanStack Query). Pages **never** import axios directly — only the typed hooks.

Hook naming:

- `use<Things>(filters)` — list query
- `use<Thing>(id)` — single fetch
- `useCreate<Thing>()`, `useUpdate<Thing>()`, `useDelete<Thing>()` — mutations
- `useDashboard<Domain>()` — aggregate KPI query

Mutations follow a consistent pattern:

1. Optimistic update (where reversible)
2. `toastSaved` on success / `toastError` on failure
3. Query invalidation by domain key
4. The page captures the loading state from `mutation.isPending` and disables the trigger

The active hospital is injected into every request automatically via `src/lib/api/client.ts::setActiveHospitalId()`, called from the `<HospitalSwitcher>` topbar component. Don't add a hospital filter to query params — the header handles it.

---

## 25. Routing conventions

App Router with two route groups:

- `src/app/(auth)/` — public shell (login, forgot password)
- `src/app/(dashboard)/` — authenticated app shell

Conventions:

- Dynamic segments use `[id]` (not `[slug]`)
- Lists at `/<domain>` (e.g. `/patients`)
- New at `/<domain>/new`
- Detail at `/<domain>/[id]`
- Sub-resources at `/<domain>/[id]/<sub>` (rare; used by visits / appointments for now)
- Inpatient uses `/inpatient` for the operational dashboard, `/inpatient/bed-board` for ward/room/bed occupancy, and `/inpatient/admissions/[id]` for patient stay detail.

Every route is reachable from `src/config/routes.ts` as a typed accessor. The route map is the source of truth — sidebar, breadcrumbs, and cross-links all read from it.

---

## 26. UI state conventions

**Server data** → TanStack Query (`useXxx(params)`). Never mirror server data into local state except for optimistic updates that immediately rollback or get reconciled.

**Filter state** → `useUrlState(defaults)`. URL is the source of truth for "what am I looking at?" so refresh / back / forward / share / bookmark all work.

**Local UI state** → `useState` / `useReducer`. Sheet open/close, dialog open/close, current step in a wizard.

**User preferences** → `useLocalStorage(key, default)`. Density choice, page size, recent patients.

**Global UI** → Zustand stores. We have three:

- `auth-store` (current user, role)
- `hospital-store` (active tenant)
- `ui-store` (sidebar collapsed)

**Form state** → React Hook Form. Always with Zod resolver. Multi-step forms share one RHF instance (see `<MultiStepForm>`) so cross-step validation and draft save work transparently.

---

## 27. Components most critical not to redesign

Treat these as load-bearing. Refactor internally if needed, but don't change the public API or visual behavior without explicit clinical/UX review:

1. `**<Button>`** — the `asChild` branch is the one we already fixed once. It MUST pass exactly one child to Slot. Don't wrap children in fragments or conditional spinners when asChild=true.
2. `**<PatientBanner>**` — allergy visibility is a patient-safety contract. Don't drop the allergy chip below md.
3. `**<ResultFlagChip>**` — every variant has icon + text + color. Don't reduce to color-only.
4. `**<ResultEntry>**` — Verify-disabled-until-acknowledged is a CLIA contract. Keyboard shortcuts are workflow-critical.
5. `**<CriticalAcknowledgeDialog>**` — captures CAP-required information. Don't make `notifiedTo` optional.
6. `**<TypedConfirmDialog>**` — used for deletes; the "type the name" gate is intentional friction.
7. `**<AdjudicationDialog>**` — paid ≤ allowed validation is a financial integrity check.
8. **Specimen timeline** — the step order maps to chain-of-custody. Don't reorder.
9. `**<DataTable>`** — every list in the app depends on this. Add features behind opt-in props; don't change defaults.
10. `**<FilterBar>` + `useUrlState**` — every list deep-links its filters. Don't migrate to internal-state-only.

---

## 28. Components safe to refactor

These are presentational/utility, not load-bearing:

- `<EmptyState>` (cosmetic — just keep the slot for icon/title/description/action)
- `<StatCard>` (cosmetic — additions welcome)
- `<Breadcrumbs>` (cosmetic)
- `<QuickFilterPills>` (newer, less critical; refactor freely)
- `<ComingSoon>` (placeholder)
- `<Stepper>` (purely visual; logic lives in MultiStepForm)
- `<DensityToggle>` (segmented control — substitute with anything keyboard-accessible)
- `<HospitalSwitcher>` (currently mock-bootstrapped — Codex will swap when API lands)

---

## 29. Workflow assumptions

If any of these change, audit the pages downstream:

1. **One active hospital per session.** The HospitalSwitcher rebuilds the global state and the query keys include hospitalId. Multi-hospital cross-views are not supported.
2. **Roles use capability strings** (`PATIENTS_VIEW`, `STAFF_MANAGE`, etc.). The mapping role → capabilities lives in `src/lib/auth/permissions.ts`. Pages call `hasCapability(role, "X")` — never check role directly.
3. **Patient MRN is the universal identifier.** Display name + MRN is the standard combo on every list row. Never show patient name without MRN (or some other id).
4. **Visits API requires a doctorId.** Walk-in check-in uses the department head as a fallback. If/when the backend relaxes this, simplify the fallback in `check-in-flow.tsx`.
5. **Claims = invoices.** Same data, two views. Stat cards on `/billing` aggregate from `useInsuranceDashboard()` + `useBillingInvoices()`. If the schemas diverge in the future, split the aggregation.
6. **Critical lab values are a hard gate.** Verify is disabled until every critical row has an ack. If/when the workflow changes (e.g. async ack via notification), preserve the gate or replace it with an equivalent.
7. **PHI drafts stay memory-only.** Patient registration uses `storage: "memory"` for `draft:patient-registration:v1`; it can restore within the same browser runtime but does not survive refresh and does not write PHI to localStorage/sessionStorage.
8. **The DOB read-back is identity verification.** Don't soften it.

---

## 30. Known UX debt

Things we left as TODO / mock seams. Search the repo for `// TODO:` for the full list.

- `**PatientForm` (edit)** and `PatientRegistrationFlow` share validation but not schemas. Could be consolidated.
- `**BookingForm`** uses `appointmentsApi.availableSlots(...)`, backed by
  `GET /appointments/slots`, to show provider slots from existing appointment
  collisions. Scheduling templates/holidays are still deferred.
- `**<WeekView>**` is a calendar skeleton — drag-rescheduling not implemented. Plug in FullCalendar / @schedule-x without breaking the `Appointment` shape.
- **Aging buckets** for A/R on `/billing` are mentioned in the dashboard but not displayed (the backend doesn't expose the data yet).
- **Lab `/laboratory/critical`** route exists in `routes.ts` but no dedicated page — the critical board on `/laboratory` covers the use case for now.
- **No "New lab order" form.** The button on the dashboard links to the queue with a filter, but ordering must currently happen from a patient chart in a future iteration.
- **Reschedule appointment** is a stub button on `/appointments/[id]`. Disabled with a tooltip.
- **Reassign provider** on visit detail is a stub. Disabled with a tooltip.
- **Provider deactivation** has no reactivate path from the list — happens via the form.
- `**/billing` Refunds hint** shows `${refundsIssued}` in the Payments Collected stat, which can look strange if zero. Cosmetic.
- **Audit logs** show entityType + id but not actor name (waiting on backend join).
- **Mobile result entry** — see §19. Acceptable degradation, but a vertical phone-first layout would be nice for night-shift bedside techs.

Newer debt (added by the pharmacy / imaging / workforce / i18n passes):

- **No "New prescription" form** — `/pharmacy` is view + verify + dispense + administer only. Prescribers create orders out-of-band. A MultiStepForm-based wizard (patient → catalog search → dose/route/freq → review) belongs on the worklist.
- **Pharmacy MAR doesn't auto-poll** — the `setInterval` re-renders local time so bucketing stays accurate but doesn't `refetch` the orders query. Wire `refetchInterval: 30_000` on `usePharmacyOrders` when the floor-nurse view is finalized.
- **Witness signature is free-text** in the dispense and admin dialogs. Good enough for the controlled-substance audit shape; production should require a second-factor (PIN, dual login).
- **Allergy crosscheck is substring-based** in `dispense-dialog.tsx`. Production should use the RxNorm/UNII coding already on `MedicationCatalogItem.allergyTerms`.
- **Imaging viewer is a placeholder** — `<StudyViewer>` slot is sized so OHIF/Cornerstone can drop in via postMessage without page shift, but the embed is deferred.
- **Imaging scheduling is a redirect stub** — `/imaging/schedule` 302s to `/imaging/orders`; the inline datetime input on the study detail handles the case. A dedicated slot-picker would still help volume schedulers.
- **Imaging report editor is a flat 4-field form** (technique / findings / impression / recommendation). The earlier section-keyboard-shortcut variant (⌘S / ⌘↵ / Alt+C / Tab) was collapsed when the canonical schema landed.
- **User CRUD is live API-backed** through `usersApi.list/get/create/update`.
  Invite/reset flows stay hidden or disabled until backend endpoints exist.
- **No "scope by department"** — role registry knows "doctor can see visits" but doesn't enforce "only Cardiology visits". Add a department dimension to `ROLE_PROFILES` + a `<DepartmentScopeChip>` on user detail.
- **Module-level translation is still partial below landing pages** — app shell, top dashboard, major module dashboards/lists, and access-preview labels respond to locale; detail pages, workflow dialogs, table/status-badge text, and fixture copy still contain English.
- **RTL is not ready** — `document.documentElement.dir` is pinned to `ltr`. Adding Arabic/Hebrew later needs an audit of every `ml-auto` / `text-left` use.
- **Permission summary heuristic is regex-based** in `permissionSummary()`. Future capabilities outside the pattern (e.g. `EXPORT_PHI`) would be miscounted. Move to a tag on the `CAPABILITIES` map.
- `**<LimitedPatientView>` is built but not yet placed** — drop it into lab/radiology/pharmacy patient context panes when the relevant module owner signs off on which fields stay.
- **Workforce dashboard not built** — `/admin` is system-wide. A dedicated `/users` count + on-duty count + recent role-changes view would shorten the daily HR loop.
- **Invite + role-change flows are UI-only** — buttons render but don't open dialogs yet. Mirror the pharmacy `<WarningAckDialog>` audit-note pattern.
- **Inventory category/unit management is backend-ready but UI-light** — catalog creation can select existing categories/units/vendors, but dedicated category/unit admin pages are not yet built.
- **Inventory medication linkage is backend-ready** — stock decrement happens when an inventory item has a `medicationId`; the catalog UI does not yet provide a rich medication picker.
- **Inventory reserve/release is not a standalone UX** — stock records expose reserved quantity, but reservation workflows need a dedicated operational pass.
- **Inpatient facilities administration is backend-ready but UI-light** — ward/room/bed CRUD exists through the API, while the current UI focuses on admission, bed-board, transfer, discharge, task, vital, medication, and supply workflows.
- **Inpatient boards are REST-polled/query-invalidated** — no WebSocket/SSE realtime board, wall-display mode, or drag-and-drop floor plan yet.

---

## 31. Future UX recommendations

When you're asked to add the next module, here's how I'd approach each:

### Imaging viewer (`/imaging`) — **shipped, see §35**

- Worklist + detail + critical board + history strip in place. DICOM viewer is still a placeholder (`<StudyViewer>`); OHIF/Cornerstone postMessage embed is the next step.
- Hanging protocols and prior-study side-by-side comparison are the high-value follow-ups.

### AI assistant (`/assistant` or modal)

- Resist the urge to make it a full page — most AI value is contextual
- A right-side `<Sheet>` triggered from any patient/encounter context, pre-loaded with that context
- Suggestions should be **explainable** — every recommendation needs a "why" link to the data it drew on
- Hard rule: AI can suggest, never act. Every AI-originated change requires a clinician confirm with an audit trail tagged `actor: ai_assistant`
- Show provenance: which model, which prompt, which retrieval sources

### Analytics command center (`/analytics`) — **shipped, see §41**

- Live command center with sticky scope bar, KPI grid, critical bottlenecks, charts, heatmap, queues, role-aware widgets, and live activity feed integration.
- Drill-down currently navigates to module worklists via `href` metadata; source-row drill-down endpoints remain a backend follow-up.

### Pharmacy workflow (`/pharmacy`) — **shipped, see §34**

- Verify → dispense → MAR pipeline + critical warning panel + reason-required cancel + allergy crosscheck override + controlled-substance witness signature are live.
- Inventory tie-in (in-stock count next to each medication) and "new prescription" wizard are the open follow-ups.

### Inpatient bed management (`/inpatient`) — **shipped, see §42**

- Live dashboard, bed board, admission detail, transfer/discharge workflows, movement timeline, care-team assignment, tasks, vitals, medication queue, and admission-linked supply consumption are in place.
- Floor-plan drag/drop, wall-display mode, and realtime board updates remain future UX passes.

### Emergency department tracking board (`/ed/board`)

- A wall-display variant (no sidebar, no nav) — designed for 65" displays at the ED nursing station
- Auto-refresh via `useQuery({ refetchInterval: 15_000 })` or SSE
- ESI acuity color coding + numeric badge (already implemented in `<AcuityBadge>`)
- Wait-time chips escalate at 45 / 90 minutes (already in `<WaitingQueue>`)
- Optional: large-font density mode for legibility from across the room

---

## 32. How to run / verify

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev          # localhost:3000
npm run typecheck    # tsc --noEmit — MUST stay green
npm run lint
npm run build        # production build
```

The Next.js dev rewrite at `/api/proxy/:path*` maps to `<NEXT_PUBLIC_API_URL>/api/v1/:path*` so client code can avoid CORS during local dev.

Before commit:

1. `npm run typecheck` — clean
2. Hit every route you changed in the dev server, check the dev log for `Children.only`, `TypeError`, `ReferenceError`, and `Module not found`
3. If you added a new list page, verify: empty state, loading state, error state, with-filter empty state
4. If you added a destructive action, verify it has a confirm
5. If you added a status, verify the badge has icon + text + color

---

## 33. Final notes

- **Codex owns the backend.** When a page or hook has a `// TODO:` pointing at an API method, that's where Codex plugs in. The UI seam stays stable.
- **Mock data lives in `src/lib/mock/`**. Realistic enough to demo against; not realistic enough to ship. When the API lands, delete the import.
- **Every page that mutates has a toast.** Every toast that fires for a reversible action has an Undo. Every toast that fires for an error has a Retry (when meaningful).
- **The visual language is dark-first, dense, and quiet.** If a future change makes a screen feel "exciting", that's a signal it's wrong for the audience.

If you're adding something new and you're not sure how it fits, find the closest existing module (patient / appointment / visit / lab / claim / invoice) and mirror its shape. Consistency across modules is more valuable than locally-optimal designs.

Welcome aboard.

---

## 34. Pharmacy / medication management

The pharmacy module mirrors `/laboratory` workflow shape (verify → dispense → administer) but layers in three safety mechanics absent from lab:

1. **Drug-allergy crosscheck at dispense.** `dispense-dialog.tsx` intersects `patient.allergies` with the medication's `allergyTerms`; on a hit the dialog renders a destructive-bordered override block with a required checkbox before the Dispense button enables. The override is appended to the dispense `notes` so the audit log shows *why* the pharmacist proceeded.
2. **Controlled-substance witness signature.** When `order.controlledSubstance === true`, both the dispense and admin dialogs require a witness signature field; submit is gated on a non-empty value. The witness name is folded into the notes string so it audits cleanly even before the backend has a dedicated witness column.
3. **Identity verification + last-given check at administration.** `administration-dialog.tsx` shows the patient identity strip + allergy chip + high-alert/controlled chips, requires the nurse to tick "patient identity verified" before submit, and surfaces a "Last administered X min ago" hint when prior administrations exist — catches double-dose mistakes before they happen.

Other patterns worth knowing:

- `**<MedicationWarningPanel>`** sorts by severity, applies destructive ring + bold to critical rows, and collapses acknowledged warnings to dense one-line summaries. Critical warnings require a written acknowledgement via `<WarningAckDialog>` (mirrors the lab CAP/CLIA contract).
- `**<CancelOrderDialog>**` replaces a plain `ConfirmDialog` for medication cancel — reason is required so downstream chart, claim, and inventory reversals have provenance.
- `**/pharmacy/mar**` is bucketed (Overdue / Due now / Next hour / Later / Recently given) and grouped by patient inside each bucket so floor nurses can give every due dose for one room before moving on. Bucketing re-renders every 60s; data poll is on the open follow-up list.
- **Color-blind safety** is preserved across the new badge family: `MedicationWarningBadge`, `ControlledSubstanceBadge`, `HighAlertMedicationBadge`, `AllergyChip`, `AdministrationStatusBadge` all pair color with icon + label; criticals add ring + bold.

Routes: `/pharmacy` (dashboard with critical banner + pipeline) · `/pharmacy/orders` (queue with queue presets + `/` `V` `D` shortcuts) · `/pharmacy/orders/[id]` (detail with timeline + warning panel) · `/pharmacy/mar` (time-bucketed nurse view) · `/pharmacy/catalog` (medication master).

---

## 35. Imaging / radiology

Mirrors `/laboratory` queue + detail shape with radiology-specific additions:

- **Critical finding workflow.** `<CriticalFindingDialog>` captures severity + finding text + notifiedTo + method (phone / in-person / secure message) + read-back confirmation in one form — every field is part of the audit row. Critical findings render with destructive ring + bold across the worklist, study detail banner, and dedicated `/imaging/critical` board (split into "Awaiting callback" vs "Documented today").
- **Workflow timeline.** `<StudyTimeline>` is a horizontal 5-step stepper (ordered → scheduled → checked_in → in_progress → completed) matching the lab specimen-timeline language so radiologists and techs read the same vocabulary across modules. Terminal states (cancelled) shade the whole strip destructive with the cancel reason inline.
- **DICOM seam, not a viewer.** `<StudyViewer>` is a passive placeholder pane sized for the real viewer. The OHIF/Cornerstone integration is documented in §31 — when it lands, the surrounding layout doesn't shift.
- **Report editor is flat.** Four fields (technique / findings / impression / recommendation) with required-to-finalize gating on findings + impression. The earlier section-stepper variant with `⌘S` / `⌘↵` / `Alt+C` shortcuts was collapsed when the canonical schema landed — re-adding the shortcuts on top of the flat shape is in the UX-debt list.
- **Patient imaging history strip** at the bottom of every study detail page. Modality chip + procedure + priority + critical chip + report status — optimized for "what did we image on this patient before?" comparison scanning.

Routes: `/imaging` (dashboard + critical banner + pipeline) · `/imaging/orders` (worklist) · `/imaging/orders/[id]` (study detail with viewer + report + history) · `/imaging/critical` (callback board) · `/imaging/schedule` (redirect stub; scheduling happens inline on study detail).

---

## 36. Workforce / access management

Source of truth: `src/lib/auth/role-profiles.ts`. Every workforce surface — `/users`, `/users/[id]`, `/admin/roles`, the role-default landing redirect — reads from `ROLE_PROFILES` rather than re-deriving from the `CAPABILITIES` map. The capability map stays authoritative; the role registry is a presentational projection of it.

```
ROLE_PROFILES[role] = {
  label, summary, defaultLanding,
  primaryModules: ModuleId[], secondaryModules?: ModuleId[],
  risk: "elevated" | "clinical" | "operational",
  elevatedNotes?: string,
}
```

Patterns this enables:

- `**<AccessPreview role={r} />**` — 4-column module strip with per-module tier (Primary / Can manage / View only / Not accessible). Comparative, not enumerated — reviewers scan, they don't read. Used on user-detail (right column, updates as the admin previews different roles), and on each `/admin/roles` card.
- **Risk-tiered ceremony.** `elevated` roles (admin, finance, HR) trigger a destructive banner on user-detail with a direct audit-log link; `clinical` roles get a softer warning; `operational` roles get no banner. `<RiskBadge>` renders inline next to `<RoleBadge>` in tables and headers.
- **Inline role + language preview before commit.** The user-detail page has Select controls that update the local preview without firing a write — admins see the resulting access strip change in real time and only commit through the (Codex-owned) change-role action.
- **Per-role default landing.** `defaultLanding(role)` powers the ForbiddenState CTA ("go to my workspace") and the post-login redirect. Receptionists land on `/reception`, doctors/nurses and department managers land on `/inpatient`, lab techs on `/laboratory`, pharmacists on `/pharmacy`, inventory managers on `/inventory`, etc.
- **Department + title + shift status + language preference** are first-class fields on the `User` type. The workforce table renders `DepartmentChip`, free-text `title`, shift-status pulse, and `LanguageChip` so HR can tell two nurses apart by their assignment, not just their name.

The 13 first-class roles (`src/lib/constants/roles.ts`): admin, doctor, nurse, receptionist, finance_staff, billing_officer, insurance_officer, lab_technician, radiology_technician, pharmacist, inventory_manager, hr_staff, department_manager. Adding a new role: add to `ROLES` + `ROLE_LABELS`, add capability mappings, add `ROLE_PROFILES` entry, add `role.<key>` translations.

Routes: `/users` (workforce table — sticky FilterBar with role + department + status + language filters) · `/users/[id]` (profile + risk banner + permission summary + access preview + inline preview controls) · `/admin/roles` (role registry sorted by risk tier with per-role access strip).

---

## 37. Multilingual / i18n

Three locales ship by default: `en`, `az` (Azərbaycanca — full Latin-Extended alphabet Ə ə Ğ ğ İ i Ö ö Ş ş Ü ü Ç ç), `ru` (Cyrillic). Inter and JetBrains Mono load `latin`, `latin-ext`, and `cyrillic` subsets in `src/app/layout.tsx` so the same font instance renders every locale — no per-page font swap, no glyph fallback.

Architecture:

- `**src/i18n/dictionaries.ts`** — flat key/value maps, one per locale. Greppable, CMS-importable, no positional placeholders. Keys are namespaced `<surface>.<element>` (e.g. `dashboard.quickActions`, `pages.inventory.lowStock`, `workforce.invite`, `forbidden.title`, `access.viewOnly`).
- `**src/i18n/provider.tsx**` — `<I18nProvider>` mounted in `Providers`. Persists choice to `localStorage["hms_locale"]` and reads `navigator.language` as a one-time hint. Updates `document.documentElement.lang` reactively so assistive tech announces the right language. Missing locale keys fall back to English and emit a one-time development warning instead of rendering blanks.
- `**useI18n()**` returns `{ t, locale, setLocale, localeTag, formatDate, formatNumber }`. `formatDate` and `formatNumber` use `Intl.*` with the active locale tag — call them instead of hardcoding `Intl.NumberFormat("en-US", …)` so currency and dates respect the user's choice.
- **No interpolation engine** — by convention, render values next to translated copy: `<span>{t("workforce.invite")} ({count})</span>`. This avoids the worst i18n footgun (positional placeholders) without adding a runtime.
- `**<LanguageSwitcher />`** lives in the topbar. Trigger shows the short autonym (`EN` / `AZ` / `RU`); dropdown lists the native autonyms (`Azərbaycanca`, `Русский`) so a user who can't read the current locale can still find theirs.

**Layout invariants under translation:**

- Chip and badge widths are content-driven; sticky FilterBars and DataTables don't reflow when Russian "Управление персоналом" replaces English "Workforce".
- Every translated heading flows through `useI18n` rather than being inlined, so language change doesn't require a remount.
- Sample sentence (`locale.sample`) round-trips Azerbaijani + Cyrillic glyphs in one string — useful for spot-checking font subset coverage.
- The visible app shell, top dashboard, major module landing dashboards/lists, inpatient dashboard/bed-board labels, and access-preview module labels now use dictionary keys and respond to the language selector.

Adding a key: add it to `enMessages`, then add Azerbaijani and Russian entries for user-visible copy. The provider will fall back to English if a locale key is missed, but the dev warning should be treated as cleanup debt. Remaining rollout is mostly detail pages, workflow dialogs, table/status-badge text, and fixture copy.

---

## 38. Capability gating + forbidden state

Per §1 ("UI permission gating with `hasCapability` is for *hiding affordances*, never enforcing access"), the frontend is responsible for not surfacing actions the user can't take. The backend remains authoritative. This pass codified the three primitives that make that contract consistent across the app:

- `**<CapabilityGate capability="X" fallback="forbidden | hide | ReactNode">…</CapabilityGate>`** (`components/auth/capability-gate.tsx`). Pass a single capability or an array (all required). Three fallback modes:
  - `"forbidden"` (default) — renders `<ForbiddenState />`, suitable for whole pages.
  - `"hide"` — renders `null`, suitable for inline buttons / row actions.
  - `<ReactNode>` — renders a custom fallback for cases where neither hide nor 403 fits.
- `**useHasCapability(capability)**` hook for the boolean branching case (rendering a different cell, choosing a tooltip, etc.).
- `**<ForbiddenState />**` (`components/shared/forbidden-state.tsx`) — standardized 403. Surfaces the current user's role badge (so they can sanity-check the signed-in account) and a "Go to my workspace" CTA pointing at `defaultLanding(role)` so a misrouted user lands somewhere productive instead of `/dashboard`. Audit-reminder copy on every render — access attempts are recorded.
- `**<LimitedPatientView />**` (`components/auth/limited-patient-view.tsx`) — low-weight band marking PHI panes that show a reduced subset (e.g. lab tech seeing only enough patient context to identify a specimen). Intentionally not destructive-toned; it sits on many panes and shouldn't compete with operational signal.

Backend `access_denied` audit rows are written through a durable audit helper before the backend raises `403`, so this frontend audit-reminder copy is meant to be literal, not aspirational.

The capability-gated sidebar (§16 `filterNavForRole`) already hides modules the role can't view; these primitives are for the inner pages and inline actions that the sidebar can't cover.

Pattern: when a user navigates directly to a route they can't read, the route's page component wraps its body in `<CapabilityGate capability="X">` so they see the styled 403 with workspace deep-link instead of a half-rendered page. When a single inline action should disappear for a role, use `fallback="hide"` next to the affordance.

---

## 39. Inventory / supply chain

Inventory is a live-integrated module, not a mock-backed page. It follows the same dense enterprise conventions as pharmacy and billing, but its primary object is stock state rather than a patient-facing clinical order.

UX shape:

- `**/inventory` dashboard** — action launcher with low-stock alerts, expiring stock, valuation, usage trend, vendor metrics, department consumption, and a live stock-lot table.
- `**/inventory/catalog`** — sticky `FilterBar`, active filter chips, dense item table, create item dialog, receive-stock action, and manage-only deactivation confirm.
- `**/inventory/stock/[id]**` — stock-lot detail with KPI strip, lot/batch/expiry/vendor context, movement history, and adjust/transfer/consume workflow dialogs.
- `**/inventory/locations**` — stock location/depot registry with central warehouse, central pharmacy, department depot, ward, OR, emergency, lab, and radiology stock location types. Filters are sticky and URL-backed by department, care setting, type, and active state.
- `**/inventory/locations/[id]**` — stock-by-location view with available quantity, valuation, low/expiring counts, lot table, and movement history.
- `**/inventory/transfers**` — transfer request list and create/request dialog. Department users can request transfer; manage roles approve/dispatch/complete through the detail page.
- `**/inventory/transfers/[id]**` — transfer workflow detail with status timeline, source/destination, lot/batch/expiry traceability, reason/comments, movement history, and guarded action buttons.
- `**/inventory/vendors**` — vendor directory with status filters and create/edit-ready API shape.
- `**/inventory/purchase-orders**` — PO worklist with draft → submitted → approved → partially received → completed/cancelled actions and receiving dialog.

Safety patterns:

- `INVENTORY_VIEW` gates every page with `<CapabilityGate>`; `INVENTORY_MANAGE` gates create, receive, adjust, direct stock transfer, consume, submit, approve, cancel, receive-PO, and transfer approval actions.
- Location/depot UX must keep scope obvious. Department managers should see their department depot, not a hospital-wide store list; inventory managers see all.
- Status badges pair icon + text + color for item type, stock state, movement type, and PO status.
- Stock adjustments require reason text; destructive or terminal actions use existing dialog primitives, not browser confirms.
- URL filter state is preserved on catalog, vendors, purchase orders, and stock detail history.

Integration notes:

- Pharmacy dispense decrements inventory only when a medication catalog record is linked to an inventory item by `medicationId`.
- Inpatient ward supply use consumes from location/department-scoped stock through the inpatient admission workflow and records inventory movement references.
- Lab/imaging/billing linkage is represented in inventory movement references and backend workflow payloads; automatic procedure-template consumption is a future pass.
- Inventory dashboard copy now uses `pages.inventory.*` dictionary keys. Inventory detail/workflow pages still have English operational copy pending the broader per-module i18n migration.
- New depot/transfer labels, care settings, location types, and transfer statuses have English, Azerbaijani, and Russian dictionary keys.

---

## 40. Notifications / activity feed

Notifications are now live-integrated in-app surfaces, not a placeholder. The UX follows the same dense operational register as lab/pharmacy critical handling:

- **Topbar center** — `components/notifications/notification-center.tsx` opens from the Bell icon, shows unread count, critical count, recent targeted notifications, mark read/unread, dismiss, archive, and bulk mark-read.
- **Global critical banner** — `components/notifications/critical-alert-banner.tsx` renders inside the dashboard shell above every page when unread critical notifications exist. It uses destructive color, alert icon, text label, heavy border/ring, and `role="alert"` / `aria-live="assertive"`.
- **Workspace** — `/notifications` has a sticky `FilterBar` for search, priority, module, and read state, plus a notification inbox and module-filtered activity feed.
- **Activity feed** — `components/notifications/activity-event-feed.tsx` groups events by day, uses module icons, priority badges, and loading/error/empty states. Dashboard uses this live feed instead of the older static activity fixture.
- **Patient-linked feed** — patient detail has an Activity tab wired to `/notifications/activity/patients/{patientId}`.

Data seams:

- `src/lib/api/notifications.ts` maps backend snake_case DTOs to UI types.
- `src/lib/hooks/use-notifications.ts` owns TanStack Query keys, polling, and mutation invalidation.
- `src/types/notifications.ts` defines notification, delivery, and activity event contracts.
- `NOTIFICATIONS_VIEW` gates `/notifications`; all authenticated operational roles receive it. `NOTIFICATIONS_MANAGE` is admin-only and currently backend-facing.

Safety rules:

- Do not hide or soften critical lab, imaging, medication, or inventory shortage notifications. They must remain impossible to miss.
- Read/unread is not clinical acknowledgement. Critical-result acknowledgement still belongs to the lab/imaging/pharmacy workflows.
- Outbound delivery channels are future-ready only; the UI should not imply email/SMS/push/pager has actually sent until background providers exist.

Routes: `/notifications` (notification inbox + module activity) · patient detail Activity tab · topbar notification sheet · global critical banner in the authenticated shell.

---

## 41. Analytics command center

Analytics is now live-integrated, not a placeholder. The page is deliberately an operations surface rather than a marketing dashboard: dense cards, compact charts, sticky filters, and module navigation are prioritized over decorative layout.

UX shape:

- `**/analytics` route** — `app/(dashboard)/analytics/page.tsx` renders `components/analytics/analytics-command-center.tsx`.
- **Sticky scope bar** — time preset (`today`, `7d`, `30d`, `custom`), custom date fields, department selector, refresh, and print/export action stay visible while scrolling.
- **KPI grid** — role-aware cards render only metrics returned by the backend for the current user's accessible modules.
- **Critical operations panel** — bottlenecks and critical findings use destructive treatment when priority is `critical`; do not soften lab, imaging, medication, or inventory emergency signals.
- **Charts** — native SVG/CSS line, bar, stacked bar, and heatmap components live in `components/analytics/analytics-charts.tsx`; no charting dependency is required yet.
- **Activity integration** — the right rail embeds `ActivityEventFeed` so the command center stays tied to the operational event stream.
- **Queues/widgets** — open work, pending claims, low stock, turnaround, workload, and notification/event metrics come from live backend aggregates.

Data seams:

- `src/lib/api/analytics.ts` maps backend snake_case DTOs to UI types.
- `src/lib/hooks/use-analytics.ts` owns TanStack Query keys and polls the command center every 60 seconds.
- `src/types/analytics.ts` defines KPI, series, queue, heatmap, range, and department contracts.
- Backend endpoints are `GET /api/v1/analytics/command-center` and `GET /api/v1/analytics/departments`.
- `ANALYTICS_VIEW` gates `/analytics` for operational roles; `ANALYTICS_MANAGE` is admin-only and reserved for future reporting administration.

i18n:

- Dashboard labels, chart titles, legends, queue copy, filter copy, trend labels, and empty/error states use `analytics.`* dictionary keys in English, Azerbaijani, and Russian.
- Keep new analytics copy flat and namespaced in `src/i18n/dictionaries.ts`; do not inline English labels into the page or chart components.

Open follow-ups:

- Drill-down currently routes to module worklists/detail pages using `href` metadata; dedicated source-row drill-down endpoints are still pending.
- Export is print-ready layout only; no backend CSV/PDF export endpoint exists yet.
- Aggregates read directly from operational tables; materialized views/caching are a production-scale follow-up.

---

## 42. Inpatient / stasionar bed management

The inpatient module is live-integrated and follows the operational-dashboard pattern rather than a decorative bed-map-first design. It is built for nurse stations, ward coordinators, physicians, and department managers working from dense queues.

UX shape:

- `**/inpatient` route** — dashboard with ward filter, occupancy KPI strip, urgent transfer/discharge/medication/task queues, admission list, and admission/transfer/discharge dialogs.
- `**/inpatient/bed-board` route** — ward/room/bed board with bed status, isolation/ICU/gender/maintenance flags, active patient context, and bed status/assignment actions.
- `**/inpatient/admissions/[id]` route** — stay detail with patient/location/status summary, movement timeline, care-team assignments, tasks, vitals, medication queue, and admission-linked supply consumption.

Data seams:

- `src/lib/api/inpatient.ts` maps backend snake_case DTOs to UI types and owns admission, ward, room, bed, movement, care-team, queue, task, vital, and supply APIs.
- `src/lib/hooks/use-inpatient.ts` owns TanStack Query keys, mutations, and invalidation for the inpatient surfaces.
- `src/types/inpatient.ts` defines admission, bed, ward, movement, queue, care-team, task, vital, supply, and audit contracts.
- `components/inpatient/`* contains status badges, bed board, movement timeline, and workflow dialogs.

Safety and scoping:

- `INPATIENT_VIEW` gates inpatient routes. `INPATIENT_MANAGE` gates admission, transfer, discharge, bed status, care-team, task, vital, and supply mutation actions.
- Backend scope remains authoritative: nurses see assigned/care-team/ward patients, doctors see attending/care-team patients, ward staff see ward patients, ICU staff see ICU patients, pharmacists see medication-linked admissions, and admin/reception/managing roles see their allowed scope.
- Finance and billing roles do not receive inpatient permissions by default.
- Status badges use icon + text + color, not color alone, for admission status, bed status, source, priority, transfer status, task status, care role, and flags.

i18n:

- Navigation, page labels, queue copy, badge labels, form labels, empty/error states, and inpatient enum labels use `pages.inpatient.*` and `inpatient.*` dictionary keys in English, Azerbaijani, and Russian.

Open follow-ups:

- Add richer facilities administration pages for ward/room/bed CRUD and bulk maintenance.
- Extend clinical documentation with field-level PHI segmentation and specialty-specific templates.
- Add realtime board updates and wall-display mode only when WebSocket/SSE is in scope.
- Add drag/drop floor plans after physical ward layouts are modeled.

---

## 43. Clinical documentation + physician orders

Clinical documentation is now live-integrated. It follows the same dense operational style as inpatient, pharmacy, lab, and imaging: queues first, patient chart context second, and no standalone database assumptions.

UX shape:

- `**/clinical` route** — documentation dashboard with unsigned notes, active physician order queue, consultation queue, active care plans, and discharge planning.
- **Patient detail Clinical Chart tab** — role-aware chart tabs for notes, orders, care plans, discharge summaries, and timeline/history.
- **Note editor** — supports doctor notes, nurse notes, SOAP, progress, admission, discharge summary, operative/procedure, consultation, and care-plan notes.
- **SOAP editor** — separate subjective/objective/assessment/plan fields; non-SOAP notes use body plus optional structured fields.
- **Order entry** — medication, laboratory, imaging, nursing, diet/activity, and consultation orders with routine/urgent/STAT priority and due time.
- **Order workflow** — ordered → acknowledged → in_progress → completed/cancelled via dialogs; cancel requires a reason.
- **Care plan UI** — goals, interventions, reassessment date, and progress-entry workflow.
- **Discharge workflow** — summary, instructions, follow-up plan, disposition, and signing.
- **Signing/amendment UX** — sign, addendum, amend, and archive actions appear only for roles with the correct capabilities.

Data seams:

- `src/types/clinical.ts` defines note, order, care plan, discharge summary, dashboard, chart, and timeline contracts.
- `src/lib/api/clinical.ts` maps backend snake_case DTOs to frontend camelCase types.
- `src/lib/hooks/use-clinical.ts` owns TanStack Query keys, mutations, and invalidation.
- `components/clinical/clinical-badges.tsx` owns note/order/care/discharge badges.
- `components/clinical/clinical-workflow-dialogs.tsx` owns note, order, care plan, discharge, addendum, amendment, order-action, and progress dialogs.
- `components/clinical/clinical-chart-panel.tsx` is the reusable patient chart surface.

Routes and permissions:

- `/clinical` is gated by `CLINICAL_VIEW`.
- Clinical authoring actions are gated by `CLINICAL_MANAGE`.
- Signing, addenda, and amendments are gated by `CLINICAL_SIGN`.
- The sidebar exposes `nav.clinicalDocs` only when `CLINICAL_VIEW` is granted.
- Role profiles include a Clinical Documentation module for physicians, nurses, ancillary readers, department managers, and limited revenue readers where appropriate.

i18n:

- New labels use `pages.clinical.`* and `clinical.*` dictionary keys in English, Azerbaijani, and Russian.
- Do not add inline English copy to new clinical surfaces; add keys in all three dictionaries.

Backend endpoints consumed:

- `GET /api/v1/clinical/dashboard`
- `GET /api/v1/clinical/patients/{patientId}/chart`
- `GET/POST /api/v1/clinical/notes`
- `POST /api/v1/clinical/notes/{noteId}/sign|amend|addenda|archive`
- `GET/POST /api/v1/clinical/orders`
- `POST /api/v1/clinical/orders/{orderId}/acknowledge|start|complete|cancel`
- `GET /api/v1/clinical/queues/orders`
- `GET /api/v1/clinical/queues/consultations`
- `GET /api/v1/clinical/queues/unsigned-notes`
- `GET/POST /api/v1/clinical/care-plans`
- `POST /api/v1/clinical/care-plans/{carePlanId}/progress`
- `GET/POST /api/v1/clinical/discharge-summaries`
- `POST /api/v1/clinical/discharge-summaries/{summaryId}/sign`

Known limitations:

- Attachments/references are metadata only; no upload/file viewer pipeline yet.
- Medication reconciliation is JSON-backed, not a full reconciliation engine.
- Clinical orders can reference lab/imaging/pharmacy/task records, but frontend does not yet auto-create downstream ancillary orders.
- Queue updates are REST/query invalidation; no WebSocket realtime yet.
- Specialty templates and field-level PHI masking beyond limited-role redaction are future work.

---

## 44. Operating architecture foundation

This phase adds the connective model that keeps the hospital working as one platform without splitting into physical databases.

Backend concepts the frontend now reflects:

- **Care settings** — ambulator, stasionar, emergency, operating_room, icu, ward, pharmacy, laboratory, radiology, dentistry, traumatology, cardiology, billing, administration. These appear on departments, staff, appointments, visits, and inventory locations.
- **Department depots** — stock locations are central database rows, not separate databases. Every department can have one or more depots, and stock lots carry `locationId` plus `careSetting`.
- **Transfer workflow** — draft → requested → approved → in_transit → completed, with rejected/cancelled terminal states. Completion preserves lot/batch/expiry and creates movement history.
- **Role-specific dashboard routing** — login redirects use `defaultLanding(role)`, and `/dashboard` itself renders live analytics KPIs and primary module links for the signed-in role.

UX rules:

- Keep depot pages dense and operational. Use tables, sticky filters, compact badges, and direct movement history instead of marketing-style cards.
- Critical stock signals must keep destructive/warning visual weight when they represent emergency shortage, expired stock, or blocked workflow.
- Do not imply WebSocket/live-transfer behavior. Current transfer pages are REST + TanStack Query.
- Do not add AI assistant, telemedicine, or separate database concepts into this UX layer until those phases are explicitly requested.

---

## 45. Emergency Department + triage board

The ED phase is now implemented as an operational workflow surface over the central hospital API. It follows the same dense table/queue/dashboard language as inpatient, clinical, inventory, lab, and imaging.

Frontend surfaces:

- `**/ed` route** — role-gated ED operational board.
- `**/ed/board` route** — alias for the same tracking board, reserved for future board-specific variants.
- **Tracking board tab** — compact ED encounter table with patient, MRN, acuity, status, arrival mode, timers, location/provider, complaint, and row actions.
- **Queues tab** — waiting room, triage, provider, lab/imaging pending, admission, discharge, and critical-patient queues.
- **Rooms tab** — ED room, trauma bay, observation, hallway, isolation, and active-patient board.
- **Ambulance tab** — ambulance-arrival focused list.
- **Workflow dialogs** — register ED arrival, triage assessment, assign provider, assign room, and set disposition.
- **Critical banner** — destructive treatment for critical queue/escalation states.

Data seams:

- `src/types/emergency.ts` defines ED encounters, rooms, acuity levels, queue bundles, timers, escalations, and payloads.
- `src/lib/api/emergency.ts` maps backend snake_case DTOs to frontend camelCase types.
- `src/lib/hooks/use-emergency.ts` owns TanStack Query keys, polling, mutations, and invalidation.
- `components/emergency/ed-badges.tsx` owns ED status, acuity, room, arrival, disposition, and flag badges.
- `components/emergency/timer-widget.tsx` owns wait/provider/lab/imaging timer display.

Routes and permissions:

- `/ed` and `/ed/board` require `ED_VIEW`.
- Arrival, triage, provider, room, escalation run, and disposition actions require `ED_MANAGE`.
- Sidebar navigation uses `nav.emergency`.
- Role profiles include the Emergency module for admin, physicians, nurses, reception, and department managers, while backend scoped RBAC remains authoritative.

i18n:

- New labels use `pages.ed.`* and `ed.*`.
- English, Azerbaijani, and Russian dictionaries all include the new ED labels.
- Do not add inline English copy to future ED controls.

Backend endpoints consumed:

- `GET /api/v1/ed/dashboard`
- `GET /api/v1/ed/encounters`
- `POST /api/v1/ed/encounters`
- `POST /api/v1/ed/encounters/{encounterId}/triage`
- `POST /api/v1/ed/encounters/{encounterId}/provider`
- `POST /api/v1/ed/encounters/{encounterId}/room`
- `POST /api/v1/ed/encounters/{encounterId}/disposition`
- `GET /api/v1/ed/rooms`
- `GET /api/v1/ed/acuity-levels`
- `GET /api/v1/ed/escalations`
- `POST /api/v1/ed/escalations/run`

Known limitations:

- No WebSocket/SSE realtime board yet; all ED views use REST polling and query invalidation.
- No EMS/CAD integration; ambulance unit is manually entered.
- No dedicated wall-display mode yet.
- ED-to-inpatient admission can create/link an admission, but the frontend does not yet select inpatient beds from the ED disposition dialog.
- Door-to-lab and door-to-imaging timers read linked order times; future work can auto-transition ED status from downstream lab/imaging events.

---

## 46. Surgery / Operating Room management

The Surgery / OR phase is now live-integrated as an operational perioperative surface over the central hospital API. It keeps the same dense workflow language as ED, inpatient, clinical, and inventory: queue/table first, role-aware actions second, and no separate database assumptions.

Frontend surfaces:

- `**/surgery` route** — role-gated OR operational board.
- `**/surgery/calendar` route** — redirects to `/surgery`; the OR schedule lives in the Calendar tab on the same operational board.
- **OR board tab** — compact surgical case table with patient, MRN, procedure, case type, priority, status, pre-op status, room, team, timers, and row actions.
- **Calendar tab** — seven-day OR schedule list with room and start-time context.
- **Rooms tab** — OR room/trauma/hybrid board with active case, OR depot, turnover minutes, and room-status controls.
- **Pre-op tab** — readiness queue for incomplete/blocked checklist items.
- **Intra-op tab** — active operation/closing queue with anesthesia-event, complication, and finish-to-PACU actions.
- **PACU tab** — recovery queue with PACU bay, recovery status, post-op status, transfer/discharge workflow.
- **Supplies tab** — OR supply usage and implant/device tracking surface.
- **Case detail panel** — selected row context for schedule, team, checklist progress, PACU, supplies, anesthesia events, and complications.

Data seams:

- `src/types/surgery.ts` defines OR rooms, surgical cases, checklists, supply usage, implants/devices, anesthesia events, complications, PACU payloads, dashboard metrics, and timers.
- `src/lib/api/surgery.ts` maps backend snake_case DTOs to frontend camelCase types and owns surgery endpoints.
- `src/lib/hooks/use-surgery.ts` owns TanStack Query keys, polling, mutations, and invalidation.
- `components/surgery/surgery-badges.tsx` owns color-safe surgery, room, pre-op, post-op, PACU, priority, and implant/device badges.
- `app/(dashboard)/surgery/page.tsx` owns the OR board, dialogs, filters, panels, and workflow controls.
- `app/(dashboard)/surgery/calendar/page.tsx` redirects to the canonical OR board route.

Routes and permissions:

- `/surgery` and `/surgery/calendar` require `SURGERY_VIEW`.
- Create case, schedule, checklist, start/end, cancel, PACU transfer/status/discharge, room status, anesthesia event, complication, and supply usage actions require `SURGERY_MANAGE`.
- Sidebar navigation uses `nav.surgery`.
- Role profiles include the Surgery module for admin, physicians, nurses, and department managers.
- Reception, finance/billing, HR, inventory-only, and ancillary-only roles do not receive surgery navigation by default; backend scoped RBAC remains authoritative.

i18n:

- New labels use `pages.surgery.`* and `surgery.*`.
- English, Azerbaijani, and Russian dictionaries all include the OR board labels, badge labels, dialog labels, empty/error states, and enum labels.
- New analytics labels for surgery use `analytics.kpi.surgicalCases`, `analytics.kpi.orDelays`, `analytics.series.surgeryPipeline`, `analytics.queue.surgeryActiveCases`, `analytics.queue.surgeryPacuQueue`, and `analytics.bottleneck.orDelays`.

Backend endpoints consumed:

- `GET /api/v1/surgery/dashboard`
- `GET /api/v1/surgery/calendar`
- `GET /api/v1/surgery/rooms`
- `POST /api/v1/surgery/rooms/{roomId}/status`
- `GET /api/v1/surgery/cases`
- `POST /api/v1/surgery/cases`
- `POST /api/v1/surgery/cases/{caseId}/schedule`
- `POST /api/v1/surgery/cases/{caseId}/pre-op-checklist`
- `POST /api/v1/surgery/cases/{caseId}/start`
- `POST /api/v1/surgery/cases/{caseId}/end`
- `POST /api/v1/surgery/cases/{caseId}/cancel`
- `POST /api/v1/surgery/cases/{caseId}/pacu/transfer`
- `POST /api/v1/surgery/cases/{caseId}/pacu/status`
- `POST /api/v1/surgery/cases/{caseId}/pacu/discharge`
- `POST /api/v1/surgery/cases/{caseId}/inventory/consume`
- `POST /api/v1/surgery/cases/{caseId}/anesthesia-events`
- `POST /api/v1/surgery/cases/{caseId}/complications`

UX rules:

- Keep OR screens dense and scan-friendly. Use compact tables, status badges with icons/text, clear action menus, and short PACU/pre-op queues.
- Do not imply live wall-board behavior; the current surface uses REST polling and query invalidation.
- Do not show finance/billing users operative detail unless backend scope and frontend capability projections are intentionally changed.
- Do not introduce AI assistant, telemedicine, external patient portal, or separate OR database concepts.

Known limitations:

- No WebSocket/SSE realtime OR wall board yet.
- No drag/drop calendar, sterile-processing workflow, surgeon preference cards, scanner-optimized supply capture, or device integration yet.
- OR room CRUD exists in the backend, but the frontend currently prioritizes room status and scheduling operations.
- PACU can create/link an inpatient admission, but the frontend does not yet select a specific inpatient bed.
- Surgical kits and implants are tracked on supply usage records, but procedure templates do not yet auto-suggest standard kits or decrement packs by template.
- Operative documentation is integrated through clinical notes, but specialty templates, co-sign rules, and formal implant registry reporting are future work.

---

## 47. AI Clinical Assistant Layer

The AI phase is implemented as an **internal, audited suggestion workspace**, not a patient-facing chatbot. It must remain visibly draft-only and must never imply hidden automation.

Frontend surfaces:

- `**/ai-assistant` route** — role-gated internal assistant workspace.
- **Safety strip** — internal-only, AI-generated draft, no orders placed, provider review required.
- **Clinical drafts tab** — SOAP, discharge summary, progress note, and nursing handoff drafting assistance for users with clinical management scope.
- **Operational summaries tab** — inventory shortage, bed occupancy, ED bottleneck, OR scheduling pressure, unread critical alert, and billing denial trend summaries.
- **Suggestions tab** — accept/reject queue for generated suggestions.
- **Audit tab** — admin-only view of AI audit events.
- **Patient-chart drawer** — `PatientAIHelper` is embedded in the clinical chart so providers can generate patient-scoped draft assistance from the chart context.
- **Analytics card** — `OperationalAISummaryCard` is embedded in the analytics command center for scoped operational summaries.

Data seams:

- `src/types/ai-assistant.ts` defines sessions, messages, suggestions, audit events, safety rules, clinical draft payloads, and operational summary payloads.
- `src/lib/api/ai-assistant.ts` maps backend snake_case DTOs into camelCase frontend types.
- `src/lib/hooks/use-ai-assistant.ts` owns TanStack Query keys, generation mutations, accept/reject mutations, and audit queries.
- `components/ai-assistant/ai-suggestion-card.tsx` owns the AI-generated draft label, accept/reject controls, and suggestion body presentation.
- `components/ai-assistant/patient-ai-helper.tsx` owns the patient-chart helper drawer.
- `components/ai-assistant/operational-ai-summary-card.tsx` owns operational summary generation.

Routes and permissions:

- `/ai-assistant` requires `AI_VIEW`.
- Suggestion generation and accept/reject actions require `AI_USE`.
- Audit events require `AI_MANAGE`.
- Role profiles include the AI module for admin, physicians, nurses, finance/billing/insurance roles, inventory managers, and department managers.
- Reception, HR, lab/radiology/pharmacy ancillary-only roles do not see AI navigation by default.
- Frontend capability gates are presentational only; backend scoped RBAC remains authoritative.

UX rules:

- Always show “AI-generated draft” and “provider review required” language near generated content.
- Never make AI controls look like order/sign/discharge/transfer buttons.
- Accepting a suggestion is a review-state action only; do not auto-create notes, orders, claims, bed moves, stock moves, or queue transitions.
- Keep the assistant as a dense operational tool. Do not create a conversational public chatbot UI or marketing-style AI landing page.
- Use existing workflow locations: patient chart for note help, analytics command center for operational summaries, and `/ai-assistant` for review/audit.

i18n:

- New labels use `nav.aiAssistant`, `pages.ai.`*, and `ai.*`.
- English, Azerbaijani, and Russian dictionaries include the new AI labels.
- Do not add inline English copy to future AI controls.

Backend endpoints consumed:

- `GET /api/v1/ai-assistant/safety-rules`
- `GET|POST /api/v1/ai-assistant/sessions`
- `GET /api/v1/ai-assistant/sessions/{sessionId}`
- `POST /api/v1/ai-assistant/sessions/{sessionId}/messages`
- `GET /api/v1/ai-assistant/suggestions`
- `POST /api/v1/ai-assistant/note-drafts`
- `POST /api/v1/ai-assistant/operational-summaries`
- `POST /api/v1/ai-assistant/suggestions/{suggestionId}/accept`
- `POST /api/v1/ai-assistant/suggestions/{suggestionId}/reject`
- `GET /api/v1/ai-assistant/audit-events`

Known limitations:

- The backend currently uses deterministic template generation; no external LLM/model provider is integrated yet.
- Accepted suggestions are not inserted into clinical note editors automatically; users must manually use reviewed text.
- No realtime AI collaboration, voice assistant, patient portal chatbot, or public chatbot.
- No autonomous diagnosis, treatment, prescribing, order placement, note signing, queue movement, stock movement, bed assignment, or claim action.
- Field-level PHI minimization beyond existing scoped RBAC remains future work.

---

## 48. Role-Focused UX Simplification

The UX simplification pass keeps all backend modules and route permissions intact, but the sidebar now uses a **daily workspace projection** instead of showing every capability a role technically has.

Primary files:

- `src/lib/constants/navigation.ts` — explicit role sidebar sections.
- `src/lib/auth/role-profiles.ts` — simpler role summaries, default landings, and daily module priorities.
- `src/app/(dashboard)/dashboard/page.tsx` — simplified daily dashboard cards; KPI/queue report panels only show for admin, finance, inventory, and department-manager roles.
- `src/i18n/dictionaries.ts` — simplified labels in English, Azerbaijani, and Russian.

Sidebar rules:

- **Receptionist** sees only front-desk work: register patient, search patient, today's appointments, check-in/arrivals, waiting room, insurance check. Do not re-add AI, reports, surgery, stock, pharmacy, lab, imaging reporting, admin, clinical notes, or inpatient management to the receptionist sidebar.
- **Doctor** sees patients, today's outpatient visits, clinical notes, orders, lab/imaging results, and Draft helper in clinic profile. Hospital profile can add inpatient patients plus ED/Surgery specialty boards.
- **Nurse** sees assigned patients, outpatient support, medication administration, clinical notes, lab/imaging results, and Draft helper in clinic profile. Hospital profile can add inpatient vitals/tasks, ward/bed board, handoffs, plus ED/Surgery unit boards.
- **Pharmacist** sees medication queue, warnings, dispense, and pharmacy stock alerts.
- **Finance/billing/insurance** sees billing, insurance, claims, payments, and denials.
- **Admin** still sees everything, grouped as Operations, Clinical, Revenue, Stock, Administration, and System.
- **Lab/Radiology/Inventory/HR/Department Manager** sidebars remain role-specific and short.

Simplified wording:

- `AI Clinical Assistant` / `AI assistant` → `Draft helper`
- `Analytics Command Center` / `Analytics` → `Reports`
- `Clinical Documentation` / `Clinical docs` → `Clinical notes`
- `Inventory` → `Stock`
- `Inventory Transfers` → `Stock transfers`
- `Inpatient / Stasionar` → `Inpatients`
- `Surgery / OR Management` → `Surgery`

Seed login references:

- Admin: `admin@example.com` / `ChangeMe123!` after bootstrap.
- Receptionist: `sofia.martinez@medicore.dev` / `Staff123!`
- Doctor: `leila.karimova@medicore.dev` / `Staff123!`
- Nurse: `maya.thompson@medicore.dev` / `Staff123!`
- Pharmacist: `hannah.williams@medicore.dev` / `Staff123!`
- Finance: `daniel.brooks@medicore.dev` / `Staff123!`
- Billing: `amara.johnson@medicore.dev` / `Staff123!`
- Lab technician: `nadia.ali@medicore.dev` / `Staff123!`
- Radiology technician: `victor.chen@medicore.dev` / `Staff123!`
- Inventory manager: `marcus.reed@medicore.dev` / `Staff123!`

Guardrail:

- Route-level capability checks still use `src/lib/auth/permissions.ts`; the simplification is presentational. Do not weaken backend RBAC or frontend forbidden-state gates to make the shorter sidebar work.

## 49. Ambulator-Only Clinic Pilot Profile

MediCore is still one hospital information system. The clinic pilot uses the same frontend, backend APIs, central PostgreSQL database, RBAC foundation, patient record, inventory/depot model, notifications, reports, and clinical workflows. It does not create a clinic product fork.

Primary files:

- `src/config/operating-profile.ts` — active operating profile. `NEXT_PUBLIC_OPERATING_PROFILE=clinic` is the default; `hospital` keeps the full hospital service-line projection available for future rollout.
- `src/lib/constants/navigation.ts` — clinic-specific role sidebar projection. Admin keeps the full hospital navigation; normal clinic users do not see Inpatients, Emergency, or Surgery in daily navigation.
- `src/lib/auth/role-profiles.ts` — `defaultLanding(role)` and `dailyModuleAccessForRole(role)` apply the active profile. Clinic doctors and nurses land on `/visits`, not `/inpatient`.
- `src/lib/auth/permissions.ts` — app-shell route gating applies the clinic service-line profile before rendering children. This is UX-level `ForbiddenState`; backend RBAC remains authoritative.
- `src/app/(dashboard)/dashboard/page.tsx` — daily workspace cards use the profile-filtered module list.
- `src/lib/api/laboratory.ts` — lab list query limits normalize `pageSize` and `limit` to the backend maximum of 200.
- `src/i18n/dictionaries.ts` — adds `nav.outpatientSupport` in English, Azerbaijani, and Russian.

Clinic profile sidebar/landing behavior:

- Receptionist: `/reception`; register patient, search patient, today's appointments, check-in/arrivals, waiting room, insurance check.
- Doctor: `/visits`; my patients, today's visits, clinical notes, orders, lab results, imaging results, Draft helper.
- Nurse: `/visits`; assigned patients, outpatient support, medication administration, clinical notes, lab results, imaging results, Draft helper.
- Lab technician: `/laboratory`; lab orders, result entry, critical results, patient search.
- Radiology: `/imaging`; imaging orders, schedule/reports, critical findings, patient search.
- Pharmacist: `/pharmacy`; medication queue, warnings, dispense, pharmacy stock alerts.
- Finance/billing/insurance: `/billing` or `/insurance`; billing, insurance, claims, payments, denials.
- Inventory manager: `/inventory`; stock, stock transfers, purchase orders, pharmacy stock alerts.
- Department manager: `/dashboard`; outpatient operations, stock, staff, reports.
- Admin: `/admin`; all modules remain visible and routeable, including Inpatients, Emergency, and Surgery.

Guardrails:

- Do not delete or rename `/inpatient`, `/inpatient/bed-board`, `/ed`, `/ed/board`, `/surgery`, `/surgery/calendar`, or related APIs/types/i18n keys.
- Do not weaken `CapabilityGate`, `canAccessPath`, backend `require_permissions`, or scoped access helpers to make clinic mode work.
- Clinic inventory uses the same central stock-location/depot and transfer model; no department databases.
- Direct backend checks remain authoritative: unrelated roles still receive backend `403` for hospital-only APIs where they lack permission, while admin can still reach those APIs.

Validation after the clinic profile:

- `npm run typecheck` passed.
- `npm run build` passed and the route manifest still includes `/inpatient`, `/ed`, and `/surgery` routes.
- Historical note: this pass originally validated against migration head `202605250005`; the current backend head is now `202605310001`.
- `PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/alembic upgrade head` passed.
- `PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/pytest -q` passed with `22 passed`.
- Seeded login smoke passed for receptionist, doctor, nurse, lab technician, pharmacist, finance, billing, inventory manager, and admin.
- Frontend role-profile smoke confirmed clinic sidebars/default landings: receptionist `/reception`, doctor/nurse `/visits`, lab `/laboratory`, pharmacist `/pharmacy`, finance/billing `/billing`, inventory `/inventory`, admin `/admin`; doctor `/inpatient` and nurse `/ed` are denied by the frontend shell while admin `/surgery` remains allowed.
- Lab API smoke passed for admin and lab technician using `limit=100` and catalog `limit=200`; backend `limit=500` still returns `422`.
- Clean `next start -p 3010` route smoke returned `200` for `/laboratory`, `/laboratory/orders`, `/inpatient`, `/ed`, `/ed/board`, `/surgery`, and `/surgery/calendar`; the temporary server was stopped.

## 50. Clinic Pilot Workflow Hardening

This pass prepares the ambulator-only clinic profile for live outpatient staff
testing without redesigning the app or removing future hospital capability.

Frontend workflow changes:

- `src/app/(dashboard)/reception/page.tsx` now delegates to a live client
  workspace instead of a static mock queue.
- `src/components/reception/reception-workspace.tsx` is the reception daily
  board. It pulls live appointments, outpatient/telehealth visits, and patient
  search results; shows waiting room, average wait, scheduled-today, and in-visit
  counts; and gives quick actions for register patient, new appointment,
  check-in, open visit, and open chart.
- `src/components/visits/check-in-flow.tsx` now marks scheduled/confirmed
  appointments as `checked_in` after creating the outpatient visit, preserving
  appointment -> check-in -> waiting-room continuity.
- `src/app/(dashboard)/visits/page.tsx` filters the clinic visit board to
  outpatient/telehealth encounters for non-admin users in clinic profile, adds
  ready/complete queue actions, and uses outpatient wording.
- `src/app/(dashboard)/visits/[id]/page.tsx` exposes explicit visit transitions:
  checked-in/triaged -> with provider, with provider -> ready, ready -> complete.
- `src/components/visits/visit-status-badge.tsx` now uses icon + text + status
  tone, preserving the no color-only status rule.
- `src/components/visits/active-encounters.tsx` adds compact ready/complete
  actions for active outpatient work.
- `src/i18n/dictionaries.ts` includes the new reception and visit workflow labels
  in English, Azerbaijani, and Russian.
- `../CHECKLIST.md` documents the lightweight live-testing gate:
  HTTPS, secret rotation, backups/restore test, role accounts, audit logs, CORS,
  environment separation, and clinic smoke tests.

Clinic UX rules after this pass:

- Reception lands directly in actionable front-desk work: search, register,
  schedule, check in, waiting room, and chart open are all one click from the
  reception board.
- Clinic doctors and nurses continue to land on `/visits`; inpatient language is
  avoided in the outpatient board.
- Normal clinic users still do not see Inpatients, Emergency, or Surgery in the
  sidebar. Admin still sees and can route to hospital modules for future rollout
  testing.
- Reception and visit boards keep dense operational tables, loading states,
  error states, and empty states. No decorative dashboard widgets were added.

Validation and smoke:

- `npm run typecheck` passed.
- `npm run build` passed.
- Temporary dev-server route smoke on port `3002` returned `200` for
  `/reception`, `/visits`, `/laboratory`, `/laboratory/orders`, `/inpatient`,
  and `/surgery`; the temporary server was stopped.
- Backend role smoke passed for receptionist, doctor, nurse, lab technician,
  radiology technician, pharmacist, finance, billing, inventory manager, and
  admin seeded users.
- API smoke confirmed doctor lab/imaging result dashboard access and nurse
  pharmacy order read access after the shared backend scoped-access fix.
- API smoke confirmed `/laboratory/orders?skip=0&limit=200` works and
  `limit=500` remains rejected by backend validation.

Known limitations:

- Reception patient search uses the existing patient list API and local result
  display; it is not yet a dedicated server-side fuzzy search service.
- Visit detail tabs still link into existing clinical/lab/imaging/pharmacy
  modules rather than embedding a full patient-chart workspace in the visit
  detail.
- Clinic pilot demo data is still intentionally small; create additional
  realistic appointments/orders/invoices/stock lots through normal workflows
  during rehearsal instead of seeding a large fake dataset.

## 51. Registration Draft and Secure Session Bug Fixes

This frontend-only pass fixes two clinic-pilot regressions without changing
backend RBAC, service-line availability, or the hospital module surface.

Files changed:

- `src/lib/hooks/use-form-draft.ts` now restores a saved form draft once per
  mount, exposes whether a draft was actually restored, returns stable helpers,
  and avoids overwriting restored drafts with initial default values.
- `src/components/shared/multi-step-form.tsx` supports an optional
  `onStepChange` callback and clamps the initial step index.
- `src/components/patients/patient-registration-flow.tsx` persists the
  registration wizard step separately from field autosave, restores a sanitized
  step after refresh, and clears both field and step draft state on Discard,
  successful registration, or "register another".
- `src/app/(dashboard)/layout.tsx` now waits for `/auth/me`, clears stale
  session state deterministically, and falls back to a hard login redirect if
  the client router does not complete the redirect.
- `src/i18n/dictionaries.ts` adds the redirecting-to-login session label in
  English, Azerbaijani, and Russian.

Behavior after the fix:

- `/patients/new` autosave preserves field values and no longer resets the
  wizard to Step 1 after the debounce interval.
- The "Draft restored" chip appears only when a draft was loaded during initial
  restore, not after every autosave write.
- Refreshing `/patients/new` restores saved field values and the sanitized
  wizard step. Discard and successful registration clear both storage keys.
- `/dashboard` no longer remains indefinitely on the secure-session loading
  screen. Missing/invalid sessions clear local auth state and redirect to login;
  valid hydrated users render the app shell.
- Clinic default landings remain unchanged: receptionist `/reception`,
  doctor/nurse `/visits`, lab `/laboratory`, radiology `/imaging`, pharmacist
  `/pharmacy`, finance/billing `/billing`, inventory `/inventory`, admin
  `/admin`.

Validation and smoke:

- `npm run typecheck` passed.
- `npm run build` passed.
- Local API health smoke passed on `http://127.0.0.1:8000/api/v1/health`.
- Receptionist `POST /api/v1/auth/login` passed and
  `GET /api/v1/auth/me` returned `200`.
- Doctor, nurse, and admin `POST /api/v1/auth/login` passed.
- Invalid session `GET /api/v1/auth/me` returned `401`, matching the dashboard
  redirect path.
- Built frontend route smoke on port `3003` returned `200` for `/login`,
  `/dashboard`, `/patients/new`, and `/visits`.

Known limitations:

- Browser automation is now installed for the repo. The historical 20-second
  wizard timing check in this note was originally verified by code path,
  typecheck/build, API smoke, and route smoke.
- No backend files, migrations, RBAC rules, or database schemas changed.

## 52. Outpatient Patient Chart Workspace

This frontend-only pass turns the existing `/patients/[id]` detail route into
a role-focused outpatient chart workspace for clinic use. It preserves the
modular backend APIs, clinic operating profile, hospital routes, and RBAC model.

Files changed:

- `src/components/patients/outpatient-chart-workspace.tsx` adds the unified
  chart workspace with sticky `PatientBanner`, active outpatient context,
  role-visible tabs, quick actions, patient summary, visit/appointment history,
  clinical notes/orders, lab history, imaging history, medication history,
  billing/insurance, and patient activity feed.
- `src/app/(dashboard)/patients/[id]/page.tsx` now renders the chart workspace
  and accepts `tab`, `visitId`, and `returnTo` query parameters.
- `src/components/clinical/clinical-chart-panel.tsx` accepts `initialTab` so the
  patient chart can open directly on clinical notes or orders while reusing the
  existing clinical dialogs and signing rules.
- `src/config/routes.ts` adds `routes.patients.chart(...)` for contextual chart
  links with `tab`, `visitId`, and `returnTo`.
- `src/lib/hooks/use-visits.ts` and `src/lib/hooks/use-appointments.ts` accept
  optional `enabled` flags so chart context panes do not fetch disallowed
  workflow data for roles that cannot view it.
- Reception, visit queue/detail, laboratory, imaging, pharmacy queue/detail, and
  MAR links now open the unified patient chart with the relevant tab/context.
- `src/i18n/dictionaries.ts` adds patient-chart labels in English, Azerbaijani,
  and Russian.

Role-focused chart behavior:

- Reception sees safe identification, demographics, visits/appointments,
  insurance/billing shortcuts, and queue return actions; deep clinical workflow
  tabs stay hidden.
- Doctors and nurses see outpatient visit context first, plus notes, orders,
  lab/imaging results, medications, and activity where their existing
  capabilities allow.
- Lab and radiology users get patient identification plus their linked
  orders/results without exposing finance/admin chart sections.
- Pharmacy users get medication history and safety warnings in chart context.
- Finance/billing/insurance users get billing, invoice, claim, policy, and
  authorization context without clinical drafting controls.
- Admin retains full chart visibility and hospital modules remain routeable.

Workflow improvements:

- Opening from reception, waiting queue, active encounters, visit detail,
  laboratory, imaging, pharmacy, or MAR lands in the same patient chart
  workspace instead of leaving users to reconstruct context across modules.
- `visitId` highlights the active/current outpatient visit and shows reason,
  provider, department, appointment, arrival time, status, vitals, allergies,
  and alerts.
- Quick actions support add note, create order, view labs, view imaging,
  billing/insurance, schedule follow-up, and return to queue, with each action shown only
  when the user's role/capability supports it.
- Patient activity uses the existing `ActivityEventFeed`/notifications
  architecture; no fake realtime or separate timeline service was added.

Validation and smoke:

- `npm run typecheck` passed.
- `npm run build` passed.
- Built frontend route smoke on port `3004` returned `200` for
  `/patients/demo-patient?tab=summary`, `/patients/demo-patient?tab=labs`,
  `/patients/demo-patient?tab=medications`, `/reception`, `/visits`,
  `/laboratory`, `/imaging/orders`, `/pharmacy/orders`, `/billing`,
  `/inpatient`, `/ed`, and `/surgery`; the temporary server was stopped.

Known limitations:

- Browser automation is still not installed, so role-by-role chart interaction
  smoke was performed through build/typecheck and route rendering rather than
  Playwright clicks.
- The chart composes existing module APIs and client hooks; it does not add a
  backend chart-aggregate endpoint yet.
- Existing module detail pages remain available. Some older module labels are
  still hardcoded from prior phases, but all newly added chart labels are in the
  shared i18n dictionaries.

## 53. Architecture Stabilization Frontend Follow-up

This pass aligned frontend pages with the live backend and added focused
workflow coverage. It did not redesign pages or remove hospital modules.

Users workflow changes:

- `/users` now uses the backend `/users` list API through `useUsers`.
- `/users/[id]` now uses the backend `/users/{id}` detail API through
  `useUser`.
- Role previews, capability summaries, filters, language controls, role badges,
  and role-based visibility were preserved.
- Saving a role now calls the backend user update endpoint. Language preference
  remains preview-only because the backend user schema does not expose a
  persisted preference field yet.
- Invite and password-reset actions are disabled with explicit titles because
  those server-side workflows are not implemented.

Audit page changes:

- Fixed the API path mismatch from `/audit/logs` to `/audit-logs`.
- `/audit-logs` now reads live backend audit rows, derives categories from the
  returned data, renders loading rows, and shows `ErrorState` on failures.
- CSV export and date-range filtering are disabled because those backend
  features are not implemented yet.

Outpatient workflow changes:

- Check-in no longer performs a second appointment-status PATCH after visit
  creation; the backend visit create flow now owns appointment check-in status.
- Added Playwright billing smoke coverage for billing-user access to
  `/billing`, invoice detail, existing payment display, and the record-payment
  sheet.
- Existing Playwright smoke coverage continues to cover protected-route login
  redirect, login, patient registration, receptionist waiting room, and doctor
  patient-chart access.

Validation results:

- `make api-types` passed.
- `npm run test:run` passed: `2` test files, `4` tests.
- `npm run typecheck` passed.
- `npm run build` passed.
- `npm run test:e2e -- --project=chromium` passed: `6` tests.
- `git diff --check` passed from the repository root.

Remaining limitations:

- User invite and language preference persistence still need backend
  implementation. Self-service password reset is intentionally hidden behind a
  static unavailable page until backend reset endpoints exist.
- Audit log CSV export, server-side date filtering, actor enrichment, and
  severity normalization remain backend/API follow-ups.
- Billing e2e uses deterministic mocked API data; full invoice/payment mutation
  coverage should be added once a stable backend test database is available for
  browser runs.

## 54. Receptionist Appointment Scheduling Fix

This pass fixes the front-desk scheduling path without broadening receptionist
access outside appointment workflow.

Root cause:

- `/appointments/new` used the right route capability (`APPOINTMENT_BOOK`) for
  receptionists.
- The page still loaded selectable doctors through the staff admin API
  (`useStaff` -> `GET /staff`), which is correctly protected by `STAFF_VIEW`.
  Receptionists do not have staff admin access, so the dependency fetch failed
  and the page showed the generic insufficient-permissions state.
- The old staff-backed picker also used staff profile ids, while appointment
  create/update payloads need provider user ids.

Frontend changes:

- `src/lib/api/appointments.ts` maps the new
  `GET /appointments/providers` scheduling-provider endpoint.
- `src/lib/hooks/use-appointments.ts` adds `useAppointmentProviders`.
- `/appointments` and `/appointments/new` use appointment providers instead of
  staff records for provider filter/picker data.
- `DoctorSelect` consumes appointment providers and returns the provider user
  id accepted by appointment create/update.
- In clinic profile, non-admin appointment department/provider choices and
  displayed schedule rows exclude hospital-only care settings (`stasionar`,
  `emergency`, `operating_room`, `icu`, and `ward`). Admin remains unrestricted.
- `permissions.test.ts` confirms receptionist can access `/appointments` and
  `/appointments/new` while remaining denied from admin/users/audit/stock,
  clinical, ED, inpatient, and surgery routes in the clinic profile.

Backend contract:

- `GET /api/v1/appointments/providers` is guarded by `appointments.view` and
  returns only scheduling-safe provider fields: user id, full name, role,
  department id/name, title, and specialization.
- Staff administration remains behind `staff.view`; receptionists still receive
  `403` from `/staff`.

Validation:

- `npm run test:run -- permissions.test.ts` passed.
- `npm run typecheck` passed.
- `npm run build` passed.
- `make api-types` passed, and `npm run typecheck` passed again afterward.

Smoke:

- Live receptionist API smoke confirmed provider picker access, `/staff` denial,
  appointment creation with patient/department/provider/date/time/reason, and
  check-in visit creation moving the appointment to `checked_in`.
- Existing local frontend server on `3000` was stale and returned a Next dev
  runtime `500`. Temporary `next start -p 3005` also hit a local `.next`
  artifact error for `@radix-ui`, while `npm run build` itself passed and
  included `/appointments` and `/appointments/new`.

## 55. Role Workflow i18n Coverage Pass

This pass converted high-priority role workflow surfaces from inline English to
the shared `useI18n` / `dictionaries.ts` pattern for English, Azerbaijani, and
Russian. No backend or API behavior changed.

Coverage improved:

- Receptionist workflows:
  - `/appointments/new` page header, booking form sections, fields, helper
    text, validation messages, placeholders, slot states, buttons, appointment
    type/status badges, and booking toasts now translate.
  - `/appointments`, `/appointments/[id]`, appointment table actions, check-in
    actions, lifecycle action labels, and appointment detail dialogs now use
    dictionary keys.
  - `/patients`, `/patients/new`, patient table, patient search, patient banner,
    registration flow, registration success, and edit form labels/errors now
    use dictionary keys.
  - `/reception/check-in` and the multi-step check-in flow now translate
    identity, insurance, intake, destination, confirmation, empty/fallback
    states, vitals labels, and workflow buttons.
- Doctor/visit workflows:
  - `/visits`, `/visits/[id]`, active encounters, waiting queue, visit status
    badges, acuity badges, and vitals strip now use dictionary keys for visible
    labels, empty states, tabs, toasts, and status text.
- Admin/core workflows:
  - `/audit-logs`, `/users`, `/users/[id]`, and the access preview card now use
    dictionary keys for page chrome, filters, table headers, buttons, status
    labels, and disabled-action tooltips.
- Finance/imaging/pharmacy/lab top-level workflows:
  - `/billing` table headers, invoice status badges, revenue rows, and recent
    invoice labels now translate.
  - `/imaging` table headers, schedule fallback, pipeline labels, order/report
    badges, priority badges, and finding severity chips now translate.
  - `/pharmacy` dashboard warning banner, marker labels, table headers,
    medication status/priority/warning/admin badges, allergy badges, controlled
    substance badges, and verification dots now translate.
  - `/laboratory` queue filters/table headers, visible-count footer, pipeline
    labels, lab order/specimen/priority/result badges, and key empty text now
    translate.

Files touched:

- `src/i18n/dictionaries.ts`
- `src/app/(dashboard)/appointments/*`
- `src/components/appointments/*`
- `src/app/(dashboard)/patients/*`
- `src/components/patients/*`
- `src/app/(dashboard)/reception/check-in/page.tsx`
- `src/app/(dashboard)/visits/*`
- `src/components/visits/*`
- `src/app/(dashboard)/audit-logs/page.tsx`
- `src/app/(dashboard)/users/*`
- `src/components/auth/access-preview.tsx`
- `src/app/(dashboard)/billing/page.tsx`
- `src/components/billing/billing-status-badge.tsx`
- `src/app/(dashboard)/imaging/page.tsx`
- `src/components/imaging/imaging-badges.tsx`
- `src/app/(dashboard)/pharmacy/page.tsx`
- `src/components/pharmacy/pharmacy-badges.tsx`
- `src/app/(dashboard)/laboratory/page.tsx`
- `src/components/laboratory/lab-status-badge.tsx`
- `scripts/i18n-audit.mjs`
- `package.json`

Lightweight i18n audit:

- Added `npm run i18n:audit`.
- The script scans the requested dashboard/component roots for likely visible
  hardcoded strings and exits successfully so it can be used during follow-up
  cleanup without blocking builds on existing legacy text.
- Current result: `866` candidate visible literals remain after this pass.

Validation:

- `npm run typecheck` passed.
- `npm run build` passed.
- `npm run test:run` passed: `2` test files, `5` tests.
- `npm run i18n:audit` passed and reported remaining candidates.

Smoke:

- Production build served with `next start -p 3100`.
- Playwright smoke injected `hms_session` and `hms_locale`, mocked API responses,
  and verified:
  - `/appointments/new` in Azerbaijani shows `Görüş təyin et`.
  - `/appointments/new` in Russian shows `Записать на прием`.
  - Azerbaijani route smoke passed for `/reception`, `/patients/new`, `/visits`,
    `/laboratory`, `/pharmacy`, and `/billing`.
  - RBAC was preserved during smoke by using receptionist for receptionist/visit
    routes, lab technician for laboratory, pharmacist for pharmacy, and billing
    officer for billing.

Remaining untranslated areas:

- Deep workbenches still have legacy candidates from `npm run i18n:audit`,
  especially billing invoice detail/list pages, insurance claim detail/list and
  forms, imaging order detail/queue/critical pages, pharmacy order/MAR/catalog
  detail dialogs, laboratory specimen/result/history detail panels, admin
  settings, and some role/profile summaries from static role metadata.
- Some clinical abbreviations and domain codes intentionally remain literal
  (`MRN`, `ESI`, `STAT`, `MAR`, modality codes, medication dose/frequency data).

## 56. Patient Chart Azerbaijani Polish - 2026-06-01

This pass tightened the patient detail/chart screen so the Azerbaijani locale no
longer mixes obvious English UI values into the first viewport.

Changes:

- `src/lib/utils/format.ts` now accepts an optional app locale for
  `formatDate`, `formatDateTime`, and `formatRelative`, using `date-fns`
  English, Azerbaijani, and Russian locales.
- `src/i18n/dictionaries.ts` adds localized short age and sex-abbreviation
  labels (`common.yearsShort`, `common.sexAbbrev.*`) in English, Azerbaijani,
  and Russian.
- `/patients/[id]` now renders localized sex and localized DOB in the page
  header instead of raw enum values like `female`.
- `PatientBanner` now renders localized DOB, age suffix, and sex abbreviation
  instead of `Jan`, `36y`, `F`, etc.
- `OutpatientChartWorkspace` now localizes patient summary dates, relative
  arrival time, appointment timestamps, appointment type values, and known
  department names such as Cardiology/Kardiologiya.

Intentionally unchanged:

- Real data values such as patient names, MRNs, insurance payer names, policy
  numbers, provider names, and free-text visit reasons remain literal.
- Unknown department names still fall back to the backend value instead of being
  guessed.

Validation:

- `npm run typecheck` passed.
- `npm run i18n:audit` passed and reported `867` remaining candidate visible
  literals from pre-existing untranslated areas.

## 57. Auth Hospital Cleanup and Staff i18n Patch - 2026-06-02

This pass fixed stale active-hospital state after auth expiry/logout and moved
the called-out staff form/page strings into dictionaries.

Changes:

- `src/store/auth-store.ts` now clears the active axios `X-Hospital-Id` value
  whenever auth state is cleared.
- `src/lib/api/client.ts` clears the active hospital id immediately when a
  non-login `401` redirects to login.
- `src/store/hospital-store.ts` now exposes `clear()` to reset selected and
  available hospitals, remove the active hospital header, and clear the scoped
  role.
- `src/lib/hooks/use-auth.ts` clears auth + hospital + query state on logout
  and syncs the React Query `["auth", "me"]` cache with the selected hospital
  role after login.
- `src/app/(dashboard)/layout.tsx` no longer treats `/me/hospitals` fetch
  failures as no-access. It renders a localized retryable load-error state and
  keeps the no-active-hospital screen localized.
- `src/components/layout/hospital-switcher.tsx` updates the React Query session
  cache when a user manually switches hospitals.
- `src/components/staff/staff-form.tsx` and
  `src/app/(dashboard)/staff/page.tsx` now use i18n keys for the staff labels
  and toasts called out by the audit, including the password-reset placeholder
  message.

Validation:

- `npm run test:run -- src/store/hospital-store.test.ts` passed.
- `npm run typecheck` passed.
- `npm run i18n:audit` passed and reported `867` remaining candidate visible
  literals from pre-existing untranslated areas.

## 58. Auth Hospital Cleanup Test + Staff Validation i18n Follow-up - 2026-06-02

This follow-up added coverage for the riskier auth-hospital behaviors and
finished the called-out staff form validation localization.

Changes:

- `src/lib/api/client.test.ts` now verifies a non-login `401` clears the active
  hospital header, so the next axios request does not carry stale
  `X-Hospital-Id`.
- `src/test/dashboard-layout.test.tsx` verifies a failed `/me/hospitals` fetch
  renders the localized retryable load-error state and does not render the
  no-active-hospital access copy.
- `src/components/staff/staff-form.tsx` now uses localized validation messages
  for required fields, invalid email, and minimum password length.
- `src/i18n/dictionaries.ts` adds `validation.passwordMin` for English,
  Azerbaijani, and Russian.

Validation:

- `npm run test:run -- src/test/dashboard-layout.test.tsx src/lib/api/client.test.ts src/store/hospital-store.test.ts` passed: `3` files, `9` tests.
- `npm run typecheck` passed.
- `npm run i18n:audit` passed and reported `867` remaining candidate visible
  literals from pre-existing untranslated areas.

## 59. Backend Seed Snapshot Note - 2026-06-02

No frontend UX or API contract changed in this pass. The backend now has a
`backend/seed/` JSON table snapshot workflow for preserving database rows; see
the "Seed Snapshot Folder - 2026-06-02" section in `HANDOFF_CODEX.md` for the
commands and current DB availability caveat.

## 60. Merge Findings Validation Closure - 2026-06-02

No frontend UX behavior changed in this pass. The remaining merge-findings
validation gap was closed by running the backend DB-backed tests against real
PostgreSQL, then re-running frontend validation.

Backend DB setup and validation:

```bash
open -a Docker
docker compose up -d db
docker compose exec -T db psql -U postgres -d postgres -v ON_ERROR_STOP=1 <<'SQL'
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'hospital_system_test';
DROP DATABASE IF EXISTS hospital_system_test;
CREATE DATABASE hospital_system_test;
SQL

cd backend
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
ALEMBIC_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/alembic upgrade head

TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
ALEMBIC_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/alembic current

PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/alembic heads

TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
ALEMBIC_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
.venv/bin/python -m pytest app/modules/staff/test_account_creation.py tests/integration/test_auth_api.py tests/db/test_migrations.py -q -rs

TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
ALEMBIC_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/python -m pytest -q -rs
```

Backend results:

- `alembic current` reported `202605310001 (head)`.
- `alembic heads` reported `202605310001 (head)`.
- Previously skipped DB-backed files passed: `31 passed`, `0 failed`, `0 skipped`.
- Full backend pytest passed: `101 passed`, `0 failed`, `0 skipped`.

Frontend validation:

```bash
cd frontend
npm run test:run
npm run typecheck
npm run i18n:audit
```

Frontend results:

- `npm run test:run` passed: `4` files, `15` tests.
- `npm run typecheck` passed.
- `npm run i18n:audit` passed and reported `867` candidate visible literals.

Final diff validation:

```bash
git diff --check
```

Result: passed with no whitespace errors.

DB URL availability caveat:

- `TEST_DATABASE_URL` was available locally after starting Docker Desktop and
  Compose PostgreSQL. The backend DB-backed tests still require a real
  PostgreSQL URL in any future shell; otherwise those tests skip by design, and
  CI is configured to fail if they skip.

Remaining risk:

- The `867` i18n audit candidates are still pre-existing untranslated areas and
  were intentionally left untouched.

## 61. Frontend E2E Hospital Access Fixture Fix - 2026-06-03

This pass fixed the remaining PR frontend failure without changing production
code.

CI status before the fix:

- Backend CI was passing.
- Frontend install, generated API check, permissions check, unit tests,
  typecheck, and build were passing.
- Only Playwright E2E was failing. Local reproduction showed `/reception`
  rendering "No active hospital access" instead of the Reception page.

Root cause:

- The dashboard layout now gates protected pages on the active hospital from
  `GET /api/v1/me/hospitals`.
- `tests/e2e/fixtures.ts` mocked `/auth/me` and workflow endpoints but did not
  mock `/me/hospitals`.
- The catch-all GET fallback returned an empty array, so the dashboard had no
  active hospital membership, no effective scoped role, and correctly rendered
  the no-access screen.

Change:

- `tests/e2e/fixtures.ts` now explicitly mocks `GET /api/v1/me/hospitals`.
- The mocked response returns one active default hospital with the exact backend
  DTO shape: `id`, `name`, `short_name`, `timezone`, `country`, `is_active`,
  `role`, `is_default`, and `membership_is_active`.
- The mock uses `state.user.role`, so receptionist, doctor, and billing specs
  get their own scoped access role.

Files changed:

- `tests/e2e/fixtures.ts`
- `../HANDOFF_CODEX.md`
- `HANDOFF_CLAUDE.md`

Validation:

- `npm run test:e2e -- --project=chromium tests/e2e/receptionist-flow.spec.ts`
  passed: `1 passed`.
- `npm run test:e2e -- --project=chromium` passed: `7 passed`.
- `git diff --check` passed with no whitespace errors.

DB-backed tests:

- No DB-backed backend tests were run in this pass. Do not treat this handoff as
  evidence that `TEST_DATABASE_URL` or `ALEMBIC_DATABASE_URL` were configured
  for backend validation.

Remaining non-blocking risk:

- `npm run i18n:audit` remains documented at `867` pre-existing candidate
  visible literals from unrelated untranslated areas. No broad i18n cleanup was
  attempted.

## 62. Auth Flow E2E CI Follow-up - 2026-06-03

After the hospital-access fixture fix was pushed, PR #1 reran CI at commit
`165c81f405c0`. Backend passed and frontend failed only in Playwright:

- `CI/frontend` run:
  `https://github.com/IbrahimAli333/hospital-system/actions/runs/26851534464`
- Failing spec: `tests/e2e/auth-flow.spec.ts`
- Observed failure: the test reached `/reception`, then the old
  `getByRole("heading", { name: "Reception" })` assertion missed the default
  5s timeout.

Root cause / test gap:

- The actual reception page H1 is the localized dictionary value
  `Reception desk`.
- The auth-flow spec reaches the dashboard through a real login/redirect path,
  so CI can include first dashboard route render plus session/hospital gate
  timing before the page heading appears.

Changes:

- `tests/e2e/auth-flow.spec.ts` now asserts the actual `Reception desk`
  heading and gives the post-login dashboard render a 15s assertion timeout.
- `tests/e2e/receptionist-flow.spec.ts` now asserts the same actual heading
  text for consistency.
- No production code changed.

Files changed:

- `tests/e2e/auth-flow.spec.ts`
- `tests/e2e/receptionist-flow.spec.ts`
- `../HANDOFF_CODEX.md`
- `HANDOFF_CLAUDE.md`

Validation:

- `CI=1 npm run test:e2e -- --project=chromium tests/e2e/auth-flow.spec.ts --workers=1`
  passed: `1 passed`.
- `CI=1 npm run test:e2e -- --project=chromium --workers=1` passed:
  `7 passed`.
- `npm run test:e2e -- --project=chromium tests/e2e/receptionist-flow.spec.ts`
  passed: `1 passed`.
- `npm run test:e2e -- --project=chromium` passed: `7 passed`.

DB-backed tests:

- No DB-backed backend tests were run in this follow-up. Do not treat this
  handoff as evidence that `TEST_DATABASE_URL` or `ALEMBIC_DATABASE_URL` were
  configured for backend validation.

Remaining non-blocking risk:

- `npm run i18n:audit` remains documented at `867` pre-existing candidate
  visible literals from unrelated untranslated areas. No broad i18n cleanup was
  attempted.

## 63. Clinical Imaging Order Bridge - 2026-06-04

The patient chart clinical order dialog now creates real radiology orders for
clinical imaging orders instead of only saving a generic clinical order.

UX behavior:

- Selecting `Imaging` in the clinical order dialog reveals imaging-only required
  fields: modality, body part, study description, and clinical indication.
- Non-imaging order types keep the prior compact form and do not send imaging
  bridge data.
- Imaging submit is disabled until title, body part, study description, and
  clinical indication are populated; modality and priority default to valid
  selections.
- The dialog sends `imagingOrder` to the frontend clinical API mapper, which
  serializes the backend typed `imaging_order` payload.
- When the patient chart has an active visit id, the clinical order payload now
  includes it so the backend can use the visit attending doctor as the imaging
  ordering provider.
- Successful clinical imaging order creation invalidates both clinical queries
  and imaging queries, so radiology queues and patient imaging history refetch.

Backend behavior relevant to frontend:

- `ClinicalOrderCreate` accepts a typed nested `imaging_order` object and
  rejects `order_type="imaging"` payloads that omit both `imaging_order` and an
  existing `linked_imaging_order_id`.
- The backend creates the `ImagingOrder` and the `ClinicalOrder` in one
  transaction and links the clinical row through `linked_imaging_order_id`.
- Patient imaging history still uses the existing doctor-scope rules; completed
  results appear through the existing imaging history endpoint once radiology
  finalizes/completes the study.

Deferred limitations:

- The selected modality must already exist in the active imaging modality
  catalog.
- Existing API callers can still link a pre-existing imaging order with
  `linked_imaging_order_id`; the UI path uses the auto-create bridge.
- No new PACS/DICOM/OHIF viewer or modality-worklist integration was added.

Files changed:

- `src/components/clinical/clinical-workflow-dialogs.tsx`
- `src/components/clinical/clinical-chart-panel.tsx`
- `src/components/clinical/clinical-workflow-dialogs.test.tsx`
- `src/components/patients/outpatient-chart-workspace.tsx`
- `src/lib/api/clinical.ts`
- `src/lib/hooks/use-clinical.ts`
- `src/types/clinical.ts`
- `src/i18n/dictionaries.ts`
- `src/lib/api/openapi.json`
- `src/lib/api/generated.d.ts`
- `../backend/app/modules/clinical/schemas.py`
- `../backend/app/modules/clinical/service.py`
- `../backend/app/modules/clinical/test_imaging_bridge.py`
- `../backend/app/modules/imaging/service.py`
- `../backend/app/modules/imaging/repository.py`
- `../HANDOFF_CODEX.md`
- `HANDOFF_CLAUDE.md`

Validation:

- `cd ../backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/python -m pytest app/modules/clinical/test_schemas.py app/modules/clinical/test_imaging_bridge.py -q` passed: `7 passed`.
- `make api-types` passed from repo root.
- `make backend-test` passed: `98 passed, 18 skipped`.
- `make backend-test-db` passed: `19 passed`.
- `make backend-alembic-heads` passed with single head `202605310001`.
- `make permissions-check` passed.
- `npm run typecheck` passed.
- `npm run lint` passed.
- `npm test -- --run` passed: `7` files, `20` tests.
- `npm run build` passed.
- `git diff --check` passed.

## 64. Architecture Review Corrections - 2026-06-04

Frontend behavior now matches the backend contract for the reviewed workflow
gaps:

- Appointment booking no longer generates synthetic slots. `BookingForm` calls
  `useAvailableAppointmentSlots()`, which reaches `GET /appointments/slots`
  through `appointmentsApi.availableSlots()` and clears a selected time if the
  returned backend slot list no longer marks it available.
- `TimeSlotPicker` is display-only; the old `buildSyntheticSlots()` helper was
  removed.
- Visit notes are no longer fabricated in `visitsApi`. `listNotes()` reads
  `/clinical/notes?visit_id=...`; `addNote()` creates a clinical note linked to
  the visit after loading the visit for `patientId`.
- Visit detail now renders visit-linked clinical notes in the Notes tab instead
  of an always-empty placeholder.
- The frontend endpoint map no longer exposes stale routes for `/users/invite`,
  `/staff/{id}/department`, `/appointments/{id}/cancel`,
  `/visits/{id}/status`, or `/visits/{id}/notes`. `/appointments/slots`
  remains because the backend route exists.
- Login no longer shows "Remember this device for 30 days"; the payload no
  longer contains `remember`, and the dead `/contact` link was replaced with
  plain administrator guidance.
- Array-backed operational paginated adapters now mark sentinel totals with
  `totalIsEstimated`; `DataTable` renders estimated totals as lower bounds
  rather than exact counts.
- `npm run generate:api-types` refreshed `src/lib/api/openapi.json` and
  `src/lib/api/generated.d.ts` for `AppointmentSlotRead`.

Current limitations:

- Appointment availability checks existing provider appointment collisions
  only. It does not yet enforce provider working templates, PTO/holidays,
  room/resource constraints, or overbooking policy.
- Visit note creation through `visitsApi.addNote()` is a compatibility adapter.
  Rich note authoring, signing, amendments, and addenda remain owned by the
  clinical note workspace.
- Most non-patient list endpoints still return arrays from the backend. The
  frontend now avoids exact-count language for touched sentinel totals, but a
  backend-wide `Page` envelope migration remains deferred.

## 65. Audit Transaction Review Cleanup - 2026-06-04

No frontend production-code changes were needed in this cleanup. The current
worktree was revalidated after the backend audit/session transaction fix was
tightened with a direct `get_db()` boundary test.

Frontend behavior confirmed:

- Patient registration drafts use memory storage only, including the wizard
  step index, so PHI drafts are not persisted to browser localStorage or
  sessionStorage.
- `useFormDraft` still supports `local`, `session`, `memory`, and `none`
  backends; PHI-heavy forms should continue to use `memory` or `none`.
- Staff suspend/reinstate/terminate actions remain wired to the live staff
  update API, and password reset actions stay hidden until backend reset
  endpoints exist.
- API modules continue to alias generated backend DTOs at the client boundary.

Validation results:

- `npm run typecheck` passed.
- `npm run lint` passed.
- `npm run test:run` passed: `5` files, `16` tests.
- `npm run build` passed.
- Repository-level `git diff --check HEAD` passed.

Backend validation recorded in `../HANDOFF_CODEX.md` includes
`make backend-test` passing with `91 passed, 18 skipped` and
`make backend-test-db` passing with `19 passed`.

Classification note:

- `frontend/package.json` and `frontend/eslint.config.mjs` are required
  validation tooling for the current `npm run lint` command. They are not part
  of the backend audit/transaction production-code fix.

## 66. Production Readiness Cleanup - 2026-06-04

Frontend changes:

- Patient registration drafts now use `useFormDraft({ storage: "memory" })`;
  the step index is memory-only too. PHI no longer persists to browser
  localStorage/sessionStorage from the registration wizard.
- `useFormDraft` now supports `local`, `session`, `memory`, and `none`
  storage backends. Keep PHI forms on `memory` or `none`.
- API modules now alias backend DTOs from `src/lib/api/generated.d.ts` instead
  of maintaining duplicate response interfaces by hand.
- Staff suspend/reinstate/terminate actions now call `useUpdateStaff()` instead
  of simulating success with timers. Password reset actions are hidden until a
  backend reset flow exists.
- `/forgot-password` is a static unavailable state that routes users back to
  login; it does not pretend to send reset instructions.
- `npm run lint` now uses `eslint .` with `eslint.config.mjs`, replacing the
  deprecated `next lint` command.

Validation:

- `npm run typecheck` passed.
- `npm run test:run` passed: `5` files, `16` tests.
- `npm run lint` passed.
- `npm run build` passed.

Remaining frontend follow-ups:

- Appointment availability now checks existing appointments, but does not yet
  model provider schedules, holidays, room capacity, overbooking rules, or
  service-specific slot templates.
- Playwright remains mocked by design; add live backend browser coverage once a
  stable test database workflow exists.
