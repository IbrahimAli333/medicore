# MediCore — Hospital System Frontend

Production-grade Next.js 15 (App Router) frontend for the MediCore hospital
management platform. Pairs with the FastAPI backend in `../backend/app`.

## Stack

| Layer            | Choice                                        | Why                                         |
|------------------|-----------------------------------------------|---------------------------------------------|
| Framework        | Next.js 15 · App Router · TypeScript          | Server components, typed routes, streaming  |
| Styling          | Tailwind CSS + CSS variables                  | Dark-first design tokens, easy theming      |
| UI primitives    | Radix UI + custom shadcn-style components     | Accessible, headless, fully styleable       |
| Forms            | React Hook Form + Zod                         | Performant, type-safe validation            |
| Data fetching    | TanStack Query + Axios                        | Caching, mutations, retries, devtools       |
| State            | Zustand                                       | Tiny global stores for UI + session         |
| Icons            | Lucide                                        | Consistent, clean SVG set                   |
| Notifications    | Sonner                                        | Dark-mode-friendly toasts                   |

## Folder layout

```
src/
├── app/                        Next.js App Router tree
│   ├── (auth)/                 Public auth shell (login, password reset)
│   ├── (dashboard)/            Authenticated app shell (sidebar + topbar)
│   │   ├── dashboard/          Global overview
│   │   ├── reception/          Receptionist queue
│   │   ├── patients/           List · register · detail
│   │   ├── insurance/          Overview · providers · claims
│   │   ├── users/              User management (+ detail)
│   │   ├── audit-logs/         Compliance trail
│   │   ├── admin/              Overview · settings · roles
│   │   └── settings/           Personal account settings
│   ├── globals.css             Design tokens + Tailwind layers
│   ├── layout.tsx              Root layout (fonts, providers, toaster)
│   └── page.tsx                Root → /dashboard
│
├── components/
│   ├── ui/                     Design system primitives (Button, Card, …)
│   ├── layout/                 Sidebar, Topbar, Logo, Breadcrumbs, UserMenu
│   ├── auth/                   LoginForm, RoleGuard
│   ├── dashboard/              StatCard, ActivityFeed, QuickActions
│   ├── patients/               PatientForm, PatientTable, status badge
│   ├── insurance/              ClaimStatusBadge (+ more as needed)
│   ├── users/                  RoleBadge, UserStatusBadge
│   ├── shared/                 DataTable, EmptyState, PageHeader
│   └── providers.tsx           React Query provider
│
├── lib/
│   ├── api/                    axios client + per-domain modules
│   ├── auth/                   server session reader + capability matrix
│   ├── constants/              roles, navigation registry
│   ├── hooks/                  useAuth, usePagination, useDebounce, …
│   └── utils/                  cn(), date/phone/currency formatters
│
├── store/                      Zustand stores (auth, ui)
├── types/                      Domain models (patient, insurance, user, audit)
├── config/                     site metadata, routes map, env access
└── middleware.ts               Edge guard for protected paths

tests/
└── e2e/                        Browser workflow specs (`*.spec.ts`)
```

## Architectural conventions

### Routing
- `routes` in `src/config/routes.ts` is the single source of truth for paths.
  All `<Link>`s and `router.push()` calls pull from it; renames are one-shot.
- Two route groups: `(auth)` for the public shell, `(dashboard)` for the
  authenticated app shell. Each group has its own `layout.tsx`.

### Navigation
- `src/lib/constants/navigation.ts` declares the entire sidebar tree, with
  per-item `roles` filters. `filterNavForRole(nav, role)` produces the
  visible tree for the current user. The sidebar is purely data-driven.

### API integration
- One axios instance in `src/lib/api/client.ts` with:
  - base URL from `NEXT_PUBLIC_API_URL` (mounted at `/api/v1`)
  - httpOnly session-cookie credentials (`withCredentials`)
  - CSRF header mirroring from the `hms_csrf` cookie for unsafe requests
  - response error normalization → `{ status, message, details }`
- Per-domain modules (`auth`, `patients`, `insurance`, `users`, `audit`)
  re-export typed functions; pages never call axios directly.
- Endpoint strings live in `src/lib/api/endpoints.ts`.
- FastAPI OpenAPI output is committed at `src/lib/api/openapi.json`, and
  generated TypeScript contracts live in `src/lib/api/generated.d.ts`.
- New or edited API clients should alias backend DTOs from `generated.d.ts`
  instead of duplicating response interfaces by hand.

### Auth
- **Server**: `src/lib/auth/session.ts` reads the session cookie via
  `next/headers`, validates it through `/auth/me`, and returns a typed
  `ServerSession` or `null`.
- **Client**: `useSession()`, `useLogin()`, `useLogout()` (TanStack Query),
  backed by `useAuthStore` (Zustand) for fast reads inside components.
- **Permissions**: `hasCapability(role, "PATIENT_DELETE")` for UI gating;
  the backend remains the source of truth.
- **Edge**: `src/middleware.ts` bounces unauthenticated users away from
  protected routes when the httpOnly session cookie is missing.

### Forms
- React Hook Form + Zod resolver. Each form ships its own schema
  (e.g. `patientFormSchema`) co-located with the component.
- `<FormField>` wraps label + control + error in one consistent block.

### Tables
- `<DataTable>` accepts `columns`, `rows`, `rowKey`, pagination props, and
  loading / empty states. Domain-specific tables (PatientTable, etc.) wrap
  it and supply their own column definitions.

### Tests
- Colocate `*.test.ts` and `*.test.tsx` beside utilities, hooks, auth/profile
  logic, components, and route-level units.
- Keep Playwright/browser journeys under `tests/e2e/*.spec.ts`.
- Shared deterministic e2e API data lives in `tests/e2e/fixtures.ts`; prefer
  those route mocks for workflow tests unless the test explicitly needs a live
  backend.

### Styling
- Tokens live in `src/app/globals.css` as HSL CSS variables (`--background`,
  `--primary`, `--surface-elevated`, etc.). Tailwind colors map to these in
  `tailwind.config.ts`, so dark mode and any future light mode just swap
  the variables.
- The look is dark-first: deep slate background, surface/surface-elevated
  layers, medical teal `--primary`. `bg-grid` and `bg-radial-fade` utilities
  produce subtle, professional backdrops.

## Running

```bash
cp .env.example .env.local
npm install
npm run dev          # http://localhost:3000
npm run test:run     # Vitest colocated tests
npm run build        # production build
npm run typecheck    # tsc --noEmit
npm run test:e2e     # Playwright browser workflows
npm run lint
```

The dev server expects the FastAPI backend at `NEXT_PUBLIC_API_URL`
(default `http://localhost:8000`). `next.config.ts` also exposes a
`/api/proxy/*` rewrite that maps to `<API_URL>/api/v1/*` for client code
that wants to avoid CORS.

## Adding a new page

1. Decide which shell it belongs in (`(auth)` or `(dashboard)`).
2. Create `src/app/<group>/<segment>/page.tsx`.
3. Add the path to `src/config/routes.ts`.
4. If it should appear in the sidebar, add it to
   `src/lib/constants/navigation.ts` with the right `roles` filter.
5. If it needs server data, fetch via the matching domain module under
   `src/lib/api/`. Don't import axios directly.

## Connecting to the backend

Every TODO comment in this codebase is wired to a specific backend
contract:

- `LoginForm.onSubmit` → `authApi.login`
- `PatientRegistrationFlow.onComplete` → `patientsApi.create`
- Patient list page → `patientsApi.list` via `useQuery`
- Department list/detail → `departmentsApi.list` / `.get`
- Staff list/detail → `staffApi.list` / `.get`
- Appointments list/calendar → `appointmentsApi.list`
- `BookingForm` → `appointmentsApi.availableSlots` + `.create`
- Visits dashboard → `visitsApi.list` (poll or stream)
- `WaitingQueue.onTake` → `visitsApi.assignProvider` + `.transition`
- Audit logs page → `auditApi.list` with `AuditListParams`
- Dashboard layout `sessionUser` → `getServerSession()`
- Hospital switcher → `hospitalsApi.listMine` (writes `X-Hospital-Id` header)

Search the repo for `// TODO:` to find them.

---

## Operational workflow modules

These are the modules in `src/app/(dashboard)/` and the patterns they
share. Add a new operational module by following the same shape.

### Reusable infrastructure

Every list page combines the same primitives:

| Concern               | Component / hook                                | Lives in                                |
|-----------------------|-------------------------------------------------|-----------------------------------------|
| Filter row            | `<FilterBar>` (search + facet selects + reset)  | `components/shared/filter-bar.tsx`      |
| Table + pagination    | `<DataTable>` + per-domain `*-table.tsx`        | `components/shared/data-table.tsx`      |
| Row kebab menu        | `<RowActions>`                                  | `components/shared/row-actions.tsx`     |
| Inline form panel     | `<Sheet>` (slide-over Dialog)                   | `components/ui/sheet.tsx`               |
| Destructive confirm   | `<ConfirmDialog>`                               | `components/shared/confirm-dialog.tsx`  |
| Multi-step forms      | `<MultiStepForm>` + `<Stepper>` + `<Step>`      | `components/shared/multi-step-form.tsx` |
| Draft persistence     | `useFormDraft({ key, form, storage })`          | `lib/hooks/use-form-draft.ts`           |
| Keyboard shortcuts    | `useKeyboardShortcut("mod+n", handler)`         | `lib/hooks/use-keyboard-shortcut.ts`    |
| Status pill           | `<StatusDot tone="success" pulse />`            | `components/shared/status-dot.tsx`      |
| Placeholder modules   | `<ComingSoon icon title features />`            | `components/shared/coming-soon.tsx`     |

### Patient registration

`PatientRegistrationFlow` (`components/patients/patient-registration-flow.tsx`)
is a six-step wizard built on `<MultiStepForm>`. One Zod schema covers all
sections; `FIELDS_BY_STEP` decides which fields are validated per `next()`.

- **Sections** — Demographics → Contact → Emergency → Insurance → Clinical → Review.
- **Draft save** — patient registration uses `useFormDraft(..., storage: "memory")`
  so PHI does not persist to localStorage/sessionStorage. A "Draft restored"
  chip surfaces only within the same browser runtime. A Discard action clears it.
- **Shortcuts** — `⌘+Enter` advances or submits the current step.
- **Submit** — calls `patientsApi.create` (TODO), clears the draft, routes
  to the patient list.

### Patient list

Sticky `<FilterBar>` with three facets (status / sex / insurance) plus a
debounced search. Each row exposes a `<RowActions>` kebab — View, Schedule
appointment, Edit, Archive. `⌘+N` from the list jumps straight into
registration.

### Departments & Staff

- `<DepartmentTable>` and `<StaffTable>` both wrap `<DataTable>` and ship
  their own column definitions and `RowAction` lists.
- The department form opens in a `<Sheet>` (slide-over) for fast create /
  edit without losing the list context.
- Staff list filters by role + department + status. The shift indicator
  (`<ShiftStatusBadge>`) animates a pulse for on-duty staff.

### Appointments

Architecture is calendar-ready without locking in a calendar library:

- `<AppointmentTable>` — list view with status + row actions.
- `<WeekView>` — 7-day grid skeleton with hourly rows and absolutely
  positioned appointment cards keyed by `startAt` + `durationMinutes`.
  Drop in FullCalendar / `@schedule-x/react` / Tremor here without
  changing the `Appointment` shape.
- `<TimeSlotPicker>` — slot grid grouped by part of day, fed by
  `appointmentsApi.availableSlots(...)`. A `buildSyntheticSlots()`
  helper is exposed so the demo runs without the API.
- `<BookingForm>` — patient → department → clinician (`<DoctorSelect>`
  auto-scopes to chosen department) → date → slot → type / reason.
- Status system covers seven states (`scheduled`, `confirmed`,
  `checked_in`, `in_progress`, `completed`, `cancelled`, `no_show`)
  rendered by `<AppointmentStatusBadge>`.

### Visits / Encounters

The operational view of every active patient:

- `<WaitingQueue>` — ordered by ESI acuity then arrival time; surfaces
  per-row "Assign" and "Take" actions plus wait-time chips that turn
  warning/destructive past 45 / 90 minutes.
- `<ActiveEncounters>` — dense card grid for in-progress and discharge-
  ready visits, each card showing vitals (with out-of-range flagging via
  `<VitalsStrip>`), assigned doctor / nurse, location, and an "Open"
  action.
- The dashboard tabs **Waiting / Active / Ready for discharge** are
  designed for a polling or WebSocket-backed `useQuery` so the page can
  upgrade to a live patient queue without a rewrite. The TODO comment on
  the `useState` in `visits/page.tsx` shows where to swap that in.
- `/visits/[id]` is the encounter workspace shell — vitals strip,
  overview / notes / orders / discharge plan tabs ready to fill in.

### Multi-hospital

`useHospitalStore` + `<HospitalSwitcher>` in the topbar drive the active
tenant. Every API request automatically picks up an `X-Hospital-Id`
header from the global `setActiveHospitalId()` hook. The current bootstrap
seeds three demo hospitals; replace `useEffect(... seed)` in
`hospital-switcher.tsx` with `useQuery(hospitalsApi.listMine)` when the
endpoint lands.

### Future modules

Stubbed pages with `<ComingSoon>` and a feature list to socialize scope:

- `/imaging` — PACS viewer (OHIF / Cornerstone).
- `/laboratory` — specimen tracking, result review, critical alerts.
- `/billing` — charge capture, statements, write-offs.
- `/analytics` — operational, financial, and quality dashboards.

Each lives in `src/app/(dashboard)/<segment>/page.tsx` so promoting a
placeholder to a real module is just replacing the page body.

### Adding a new operational module

1. Add the routes to `src/config/routes.ts`.
2. Add the sidebar entry (with `roles` filter) to
   `src/lib/constants/navigation.ts`.
3. Add capabilities to `src/lib/auth/permissions.ts` (used for UI
   affordance gating; the backend still enforces).
4. Add the domain type under `src/types/<name>.ts` and the API module
   under `src/lib/api/<name>.ts`, re-exporting from `lib/api/index.ts`.
5. Build the list page with `<PageHeader>`, `<FilterBar sticky>`, and a
   per-domain `*Table` wrapping `<DataTable>`. Use `<RowActions>` for
   row-level operations.
6. Reach for `<Sheet>` for create / edit panels and `<MultiStepForm>`
   for any flow over three sections.
