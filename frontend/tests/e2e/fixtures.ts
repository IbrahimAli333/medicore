import { type BrowserContext, type Page, type Route } from "@playwright/test";

const API_BASE = "http://localhost:8000";
const FRONTEND_BASE = process.env.PLAYWRIGHT_BASE_URL ?? `http://localhost:${process.env.PLAYWRIGHT_PORT ?? "3100"}`;

type E2EUser = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  must_change_password?: boolean;
};

// Endpoints the backend still serves while must_change_password is set.
const PASSWORD_CHANGE_ALLOWED_PATHS = new Set(["/auth/login", "/auth/logout", "/auth/me", "/auth/change-password"]);

export const e2eUsers: Record<"receptionist" | "doctor" | "billing", E2EUser> = {
  receptionist: {
    id: "00000000-0000-4000-8000-000000000101",
    email: "receptionist@example.com",
    full_name: "Riley Reception",
    role: "receptionist",
    is_active: true,
    created_at: "2026-01-01T08:00:00Z",
    updated_at: "2026-01-01T08:00:00Z",
  },
  doctor: {
    id: "00000000-0000-4000-8000-000000000102",
    email: "doctor@example.com",
    full_name: "Dr. Dana Carter",
    role: "doctor",
    is_active: true,
    created_at: "2026-01-01T08:00:00Z",
    updated_at: "2026-01-01T08:00:00Z",
  },
  billing: {
    id: "00000000-0000-4000-8000-000000000103",
    email: "billing@example.com",
    full_name: "Blake Billing",
    role: "billing_officer",
    is_active: true,
    created_at: "2026-01-01T08:00:00Z",
    updated_at: "2026-01-01T08:00:00Z",
  },
};

export const e2ePatient = {
  id: "00000000-0000-4000-8000-000000000201",
  medical_record_number: "MRN-E2E-001",
  first_name: "Jane",
  middle_name: null,
  last_name: "Carter",
  date_of_birth: "1988-04-12",
  gender: "female",
  email: "jane.carter@example.com",
  phone: "+15555550100",
  address: "12 Clinic Ave, Austin, TX",
  address_line1: "12 Clinic Ave",
  address_line2: null,
  city: "Austin",
  state: "TX",
  postal_code: "78701",
  country: "United States",
  emergency_contact_name: "Morgan Carter",
  emergency_contact_relationship: "Spouse",
  emergency_contact_phone: "+15555550101",
  insurance_company_id: null,
  insurance_provider_name: "Aetna",
  insurance_policy_number: "POL-E2E-001",
  allergies: "Penicillin",
  notes: "E2E fixture patient.",
  status: "active",
  is_deleted: false,
  created_by_id: e2eUsers.receptionist.id,
  updated_by_id: null,
  created_at: "2026-05-27T08:00:00Z",
  updated_at: "2026-05-27T08:00:00Z",
};

export const e2eDepartment = {
  id: "00000000-0000-4000-8000-000000000401",
  code: "FAM",
  name: "Family Medicine",
  description: "Family medicine clinic",
  care_setting: "ambulator",
  is_active: true,
  is_deleted: false,
  created_by_id: e2eUsers.receptionist.id,
  updated_by_id: null,
  deleted_by_id: null,
  deleted_at: null,
  created_at: "2026-05-27T08:00:00Z",
  updated_at: "2026-05-27T08:00:00Z",
};

function e2eHospitalForRole(role: string) {
  return {
    id: "00000000-0000-4000-8000-000000000001",
    name: "MediCore E2E Hospital",
    short_name: "E2E",
    timezone: "America/Chicago",
    country: "US",
    is_active: true,
    role,
    is_default: true,
    membership_is_active: true,
  };
}

const e2eAppointment = {
  id: "00000000-0000-4000-8000-000000000301",
  patient_id: e2ePatient.id,
  doctor_id: e2eUsers.doctor.id,
  department_id: e2eDepartment.id,
  appointment_type: "consultation",
  status: "scheduled",
  reason: "Annual follow-up",
  start_at: "2026-05-27T14:00:00Z",
  end_at: "2026-05-27T14:30:00Z",
  notes: null,
  created_at: "2026-05-27T08:00:00Z",
  updated_at: "2026-05-27T08:00:00Z",
  patient: {
    id: e2ePatient.id,
    medical_record_number: e2ePatient.medical_record_number,
    first_name: e2ePatient.first_name,
    middle_name: null,
    last_name: e2ePatient.last_name,
    date_of_birth: e2ePatient.date_of_birth,
    gender: e2ePatient.gender,
  },
  doctor: {
    id: e2eUsers.doctor.id,
    full_name: e2eUsers.doctor.full_name,
    role: e2eUsers.doctor.role,
  },
  department: {
    id: e2eDepartment.id,
    code: e2eDepartment.code,
    name: e2eDepartment.name,
  },
};

export const e2eVisit = {
  id: "00000000-0000-4000-8000-000000000302",
  patient_id: e2ePatient.id,
  appointment_id: e2eAppointment.id,
  attending_doctor_id: e2eUsers.doctor.id,
  assigned_nurse_id: null,
  department_id: e2eAppointment.department_id,
  visit_type: "outpatient",
  care_setting: "ambulator",
  reason_for_visit: "Annual follow-up",
  service_type: "consultation",
  status: "checked_in",
  acuity: 4,
  admitted_at: "2026-05-27T13:45:00Z",
  triaged_at: null,
  seen_at: null,
  discharged_at: null,
  vitals_captured_at: "2026-05-27T13:46:00Z",
  temperature_c: 37.1,
  heart_rate: 78,
  systolic_bp: 120,
  diastolic_bp: 80,
  spo2: 98,
  respiratory_rate: null,
  pain_score: 1,
  notes: null,
  created_by_id: e2eUsers.receptionist.id,
  updated_by_id: null,
  created_at: "2026-05-27T13:45:00Z",
  updated_at: "2026-05-27T13:45:00Z",
  patient: e2eAppointment.patient,
  attending_doctor: e2eAppointment.doctor,
  assigned_nurse: null,
  department: e2eAppointment.department,
};

export const e2eBillingInvoice = {
  id: "00000000-0000-4000-8000-000000000501",
  invoice_number: "INV-E2E-001",
  patient_id: e2ePatient.id,
  visit_id: e2eVisit.id,
  appointment_id: e2eAppointment.id,
  insurance_claim_id: null,
  status: "issued",
  issue_date: "2026-05-27",
  due_date: "2026-06-10",
  subtotal_amount: "200.00",
  insurance_responsibility_amount: "0.00",
  patient_responsibility_amount: "200.00",
  paid_amount: "75.00",
  refunded_amount: "0.00",
  balance_amount: "125.00",
  notes: "E2E billing fixture.",
  created_at: "2026-05-27T14:15:00Z",
  updated_at: "2026-05-27T14:20:00Z",
  patient: {
    id: e2ePatient.id,
    medical_record_number: e2ePatient.medical_record_number,
    first_name: e2ePatient.first_name,
    middle_name: null,
    last_name: e2ePatient.last_name,
  },
  visit: {
    id: e2eVisit.id,
    visit_type: e2eVisit.visit_type,
    service_type: e2eVisit.service_type,
    status: e2eVisit.status,
    reason_for_visit: e2eVisit.reason_for_visit,
    admitted_at: e2eVisit.admitted_at,
  },
  insurance_claim: null,
  line_items: [
    {
      id: "00000000-0000-4000-8000-000000000502",
      invoice_id: "00000000-0000-4000-8000-000000000501",
      visit_id: e2eVisit.id,
      service_date: "2026-05-27",
      service_code: "OFFICE-VISIT",
      cpt_code: "99213",
      description: "Office visit",
      revenue_category: "professional",
      quantity: "1",
      unit_price: "200.00",
      total_amount: "200.00",
      insurance_responsibility_amount: "0.00",
      patient_responsibility_amount: "200.00",
      status: "active",
      is_void: false,
      created_at: "2026-05-27T14:15:00Z",
      updated_at: "2026-05-27T14:15:00Z",
    },
  ],
  payments: [
    {
      id: "00000000-0000-4000-8000-000000000503",
      invoice_id: "00000000-0000-4000-8000-000000000501",
      patient_id: e2ePatient.id,
      amount: "75.00",
      refunded_amount: "0.00",
      payment_method: "card",
      payment_reference: "E2E-CARD-001",
      status: "posted",
      paid_at: "2026-05-27T14:20:00Z",
      voided_at: null,
      notes: "E2E payment fixture.",
      created_at: "2026-05-27T14:20:00Z",
      updated_at: "2026-05-27T14:20:00Z",
    },
  ],
};

function corsHeaders(route: Route) {
  const origin = route.request().headers().origin ?? FRONTEND_BASE;
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "content-type,x-csrf-token,x-hospital-id",
    "Access-Control-Allow-Methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
  };
}

async function fulfillJson(route: Route, body: unknown, status = 200, headers: Record<string, string> = {}) {
  await route.fulfill({
    status,
    contentType: "application/json",
    headers: { ...corsHeaders(route), ...headers },
    body: JSON.stringify(body),
  });
}

export async function addSessionCookies(context: BrowserContext) {
  const cookies = [
    { name: "hms_session", value: "e2e-session", httpOnly: true },
    { name: "hms_csrf", value: "e2e-csrf", httpOnly: false },
  ].flatMap((cookie) => [
    { ...cookie, url: FRONTEND_BASE, sameSite: "Lax" as const, secure: false },
    { ...cookie, url: API_BASE, sameSite: "Lax" as const, secure: false },
  ]);
  await context.addCookies(cookies);
}

type E2EVisitRecord = {
  id: string;
  patient_id: string;
  appointment_id: string | null;
  attending_doctor_id: string | null;
  assigned_nurse_id: string | null;
  department_id: string | null;
  visit_type: string;
  care_setting: string;
  reason_for_visit: string;
  service_type: string;
  status: string;
  acuity: number | null;
  admitted_at: string | null;
  triaged_at: string | null;
  seen_at: string | null;
  discharged_at: string | null;
  vitals_captured_at: string | null;
  temperature_c: number | null;
  heart_rate: number | null;
  systolic_bp: number | null;
  diastolic_bp: number | null;
  spo2: number | null;
  respiratory_rate: number | null;
  pain_score: number | null;
  notes: string | null;
  created_by_id: string | null;
  updated_by_id: string | null;
  created_at: string;
  updated_at: string;
  patient: typeof e2eAppointment.patient;
  attending_doctor: { id: string; full_name: string; role: string } | null;
  assigned_nurse: null;
  department: typeof e2eAppointment.department;
};

type MockHospitalApiOptions = {
  visits?: E2EVisitRecord[];
  /** UI language saved for the browser session. Defaults to English, which the specs assert against. */
  locale?: "en" | "az" | "ru";
};

// The app starts new users in Azerbaijani. Workflow specs assert English copy,
// so they pin English the same way a user's saved language choice would.
export async function pinLocale(page: Page, locale: "en" | "az" | "ru" = "en") {
  await page.addInitScript((value) => {
    window.localStorage.setItem("hms_locale", value);
  }, locale);
}

type VisitPayload = Partial<E2EVisitRecord> & {
  patient_id?: string;
  appointment_id?: string | null;
  attending_doctor_id?: string | null;
  assigned_nurse_id?: string | null;
  department_id?: string | null;
  visit_type?: string;
  care_setting?: string;
  reason_for_visit?: string;
  service_type?: string;
  status?: string;
};

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function doctorRead(userId: string | null | undefined) {
  if (userId !== e2eUsers.doctor.id) return null;
  return {
    id: e2eUsers.doctor.id,
    full_name: e2eUsers.doctor.full_name,
    role: e2eUsers.doctor.role,
  };
}

function withVisitRelations(visit: E2EVisitRecord): E2EVisitRecord {
  return {
    ...visit,
    patient: e2eAppointment.patient,
    attending_doctor: doctorRead(visit.attending_doctor_id),
    assigned_nurse: null,
    department: e2eAppointment.department,
  };
}

function createVisitFromPayload(payload: VisitPayload, actor: E2EUser): E2EVisitRecord {
  const now = new Date().toISOString();
  const status = payload.status ?? "checked_in";
  return withVisitRelations({
    id: "00000000-0000-4000-8000-000000000303",
    patient_id: payload.patient_id ?? e2ePatient.id,
    appointment_id: payload.appointment_id ?? null,
    attending_doctor_id: payload.attending_doctor_id ?? null,
    assigned_nurse_id: payload.assigned_nurse_id ?? null,
    department_id: payload.department_id ?? e2eDepartment.id,
    visit_type: payload.visit_type ?? "outpatient",
    care_setting: payload.care_setting ?? "ambulator",
    reason_for_visit: payload.reason_for_visit ?? "Walk-in visit",
    service_type: payload.service_type ?? "consultation",
    status,
    acuity: payload.acuity ?? null,
    admitted_at: payload.admitted_at ?? now,
    triaged_at: payload.triaged_at ?? (status === "triaged" || status === "with_provider" ? now : null),
    seen_at: payload.seen_at ?? (status === "with_provider" ? now : null),
    discharged_at: payload.discharged_at ?? null,
    vitals_captured_at: payload.vitals_captured_at ?? null,
    temperature_c: payload.temperature_c ?? null,
    heart_rate: payload.heart_rate ?? null,
    systolic_bp: payload.systolic_bp ?? null,
    diastolic_bp: payload.diastolic_bp ?? null,
    spo2: payload.spo2 ?? null,
    respiratory_rate: payload.respiratory_rate ?? null,
    pain_score: payload.pain_score ?? null,
    notes: payload.notes ?? null,
    created_by_id: actor.id,
    updated_by_id: actor.id,
    created_at: now,
    updated_at: now,
    patient: e2eAppointment.patient,
    attending_doctor: null,
    assigned_nurse: null,
    department: e2eAppointment.department,
  });
}

export async function mockHospitalApi(
  page: Page,
  user: E2EUser = e2eUsers.receptionist,
  options: MockHospitalApiOptions = {},
) {
  await pinLocale(page, options.locale ?? "en");

  const state = {
    user,
    visits: clone(options.visits ?? [e2eVisit as E2EVisitRecord]),
    setUser(nextUser: E2EUser) {
      state.user = nextUser;
    },
  };

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/api\/v1/, "");

    if (request.method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: corsHeaders(route) });
      return;
    }

    if (state.user.must_change_password && !PASSWORD_CHANGE_ALLOWED_PATHS.has(path)) {
      await fulfillJson(route, { detail: "Password change required" }, 403);
      return;
    }

    if (path === "/auth/change-password" && request.method() === "POST") {
      state.user = { ...state.user, must_change_password: false };
      await fulfillJson(route, state.user);
      return;
    }

    if (path === "/auth/login" && request.method() === "POST") {
      await fulfillJson(route, state.user, 200, {
        "Set-Cookie": "hms_session=e2e-session; Path=/; HttpOnly; SameSite=Lax",
      });
      return;
    }

    if (path === "/auth/me") {
      await fulfillJson(route, state.user);
      return;
    }

    if (path === "/me/hospitals" && request.method() === "GET") {
      await fulfillJson(route, [e2eHospitalForRole(state.user.role)]);
      return;
    }

    if (path === "/departments" && request.method() === "GET") {
      await fulfillJson(route, {
        items: [e2eDepartment],
        total: 1,
        page: Number(url.searchParams.get("page") ?? "1"),
        page_size: Number(url.searchParams.get("page_size") ?? url.searchParams.get("limit") ?? "25"),
        has_next: false,
      });
      return;
    }

    if (path === "/staff" && request.method() === "GET") {
      await fulfillJson(route, {
        items: [],
        total: 0,
        page: Number(url.searchParams.get("page") ?? "1"),
        page_size: Number(url.searchParams.get("page_size") ?? url.searchParams.get("limit") ?? "25"),
        has_next: false,
      });
      return;
    }

    if (path === "/appointments") {
      await fulfillJson(route, [e2eAppointment]);
      return;
    }

    if (path === "/appointments/providers" && request.method() === "GET") {
      await fulfillJson(route, [
        {
          id: e2eUsers.doctor.id,
          full_name: e2eUsers.doctor.full_name,
          role: "doctor",
          department_id: e2eDepartment.id,
          department_name: e2eDepartment.name,
          title: "Family Medicine",
          specialization: "Family Medicine",
        },
      ]);
      return;
    }

    if (path === "/visits" && request.method() === "GET") {
      await fulfillJson(route, state.visits.map(withVisitRelations));
      return;
    }

    if (path === "/visits" && request.method() === "POST") {
      const visit = createVisitFromPayload(request.postDataJSON() as VisitPayload, state.user);
      state.visits = [visit, ...state.visits];
      await fulfillJson(route, visit, 201);
      return;
    }

    const assignProviderMatch = path.match(/^\/visits\/([^/]+)\/assign-provider$/);
    if (assignProviderMatch && request.method() === "POST") {
      const payload = request.postDataJSON() as { attending_doctor_id: string; assigned_nurse_id?: string | null };
      const visit = state.visits.find((item) => item.id === assignProviderMatch[1]);
      if (!visit) {
        await fulfillJson(route, { detail: "Visit not found" }, 404);
        return;
      }
      visit.attending_doctor_id = payload.attending_doctor_id;
      visit.assigned_nurse_id = payload.assigned_nurse_id ?? null;
      visit.updated_by_id = state.user.id;
      visit.updated_at = new Date().toISOString();
      await fulfillJson(route, withVisitRelations(visit));
      return;
    }

    const takeMatch = path.match(/^\/visits\/([^/]+)\/take$/);
    if (takeMatch && request.method() === "POST") {
      const visit = state.visits.find((item) => item.id === takeMatch[1]);
      if (!visit) {
        await fulfillJson(route, { detail: "Visit not found" }, 404);
        return;
      }
      const now = new Date().toISOString();
      visit.attending_doctor_id = state.user.id;
      visit.status = "with_provider";
      visit.triaged_at = visit.triaged_at ?? now;
      visit.seen_at = visit.seen_at ?? now;
      visit.updated_by_id = state.user.id;
      visit.updated_at = now;
      await fulfillJson(route, withVisitRelations(visit));
      return;
    }

    const visitMatch = path.match(/^\/visits\/([^/]+)$/);
    if (visitMatch && request.method() === "GET") {
      const visit = state.visits.find((item) => item.id === visitMatch[1]);
      await fulfillJson(route, visit ? withVisitRelations(visit) : { detail: "Visit not found" }, visit ? 200 : 404);
      return;
    }

    if (visitMatch && request.method() === "PATCH") {
      const visit = state.visits.find((item) => item.id === visitMatch[1]);
      if (!visit) {
        await fulfillJson(route, { detail: "Visit not found" }, 404);
        return;
      }
      Object.assign(visit, request.postDataJSON() as VisitPayload, {
        updated_by_id: state.user.id,
        updated_at: new Date().toISOString(),
      });
      await fulfillJson(route, withVisitRelations(visit));
      return;
    }

    if (path === "/billing/dashboard") {
      await fulfillJson(route, {
        invoice_count: 1,
        outstanding_balance: "125.00",
        patient_balance: "125.00",
        insurance_responsibility: "0.00",
        payments_collected: "75.00",
        refunds_issued: "0.00",
        draft_invoices: 0,
        issued_invoices: 1,
        partially_paid_invoices: 0,
        paid_invoices: 0,
        voided_invoices: 0,
        refunded_invoices: 0,
        recent_invoices: [e2eBillingInvoice],
      });
      return;
    }

    if (path === "/billing/invoices" && request.method() === "GET") {
      await fulfillJson(route, [e2eBillingInvoice]);
      return;
    }

    if (path === `/billing/invoices/${e2eBillingInvoice.id}` && request.method() === "GET") {
      await fulfillJson(route, e2eBillingInvoice);
      return;
    }

    if (path === "/billing/audit-events" && request.method() === "GET") {
      await fulfillJson(route, [
        {
          id: "00000000-0000-4000-8000-000000000504",
          actor_id: e2eUsers.billing.id,
          entity_type: "billing_invoice",
          entity_id: e2eBillingInvoice.id,
          action: "invoice.issued",
          patient_id: e2ePatient.id,
          invoice_id: e2eBillingInvoice.id,
          payment_id: null,
          details: null,
          created_at: "2026-05-27T14:16:00Z",
        },
      ]);
      return;
    }

    if (path === "/patients" && request.method() === "GET") {
      await fulfillJson(route, [e2ePatient]);
      return;
    }

    if (path === "/patients" && request.method() === "POST") {
      await fulfillJson(route, e2ePatient, 201);
      return;
    }

    if (path === `/patients/${e2ePatient.id}`) {
      await fulfillJson(route, e2ePatient);
      return;
    }

    if (request.method() === "GET") {
      await fulfillJson(route, []);
      return;
    }

    await fulfillJson(route, {}, 204);
  });

  return state;
}
