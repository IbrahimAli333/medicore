type PatientChartLinkOptions = {
  tab?: string;
  visitId?: string | number;
  returnTo?: string;
};

/**
 * Centralized route map. Pages and links should pull from here so that
 * renames are one-shot.
 */
export const routes = {
  // public
  login: "/login",
  forgotPassword: "/forgot-password",
  // signed in, but reachable before the workspace loads
  changePassword: "/change-password",

  // app shell
  dashboard: "/dashboard",
  notifications: "/notifications",
  forbidden: "/forbidden",
  reception: "/reception",
  checkIn: "/reception/check-in",
  receptionSearch: "/reception/search",

  patients: {
    list: "/patients",
    new: "/patients/new",
    detail: (id: string | number) => `/patients/${id}`,
    chart: (id: string | number, options: PatientChartLinkOptions = {}) => {
      const params = new URLSearchParams();
      if (options.tab) params.set("tab", options.tab);
      if (options.visitId) params.set("visitId", String(options.visitId));
      if (options.returnTo) params.set("returnTo", options.returnTo);
      const query = params.toString();
      return query ? `/patients/${id}?${query}` : `/patients/${id}`;
    },
  },

  departments: {
    list: "/departments",
    detail: (id: string | number) => `/departments/${id}`,
  },

  staff: {
    list: "/staff",
    detail: (id: string | number) => `/staff/${id}`,
  },

  appointments: {
    list: "/appointments",
    new: "/appointments/new",
    detail: (id: string | number) => `/appointments/${id}`,
  },

  visits: {
    list: "/visits",
    detail: (id: string | number) => `/visits/${id}`,
  },

  inpatient: {
    list: "/inpatient",
    bedBoard: "/inpatient/bed-board",
    admissionDetail: (id: string | number) => `/inpatient/admissions/${id}`,
  },

  ed: {
    list: "/ed",
    board: "/ed/board",
  },

  surgery: {
    list: "/surgery",
    calendar: "/surgery/calendar",
    caseDetail: (id: string | number) => `/surgery/cases/${id}`,
  },

  aiAssistant: "/ai-assistant",

  clinical: {
    list: "/clinical",
  },

  insurance: {
    list: "/insurance",
    providers: "/insurance/providers",
    policies: "/insurance/policies",
    policyDetail: (id: string | number) => `/insurance/policies/${id}`,
    claims: "/insurance/claims",
    claimDetail: (id: string | number) => `/insurance/claims/${id}`,
  },

  users: {
    list: "/users",
    detail: (id: string | number) => `/users/${id}`,
  },

  auditLogs: "/audit-logs",

  admin: {
    overview: "/admin",
    settings: "/admin/settings",
    roles: "/admin/roles",
  },

  billing: {
    list: "/billing",
    invoices: "/billing/invoices",
    invoiceDetail: (id: string | number) => `/billing/invoices/${id}`,
  },

  laboratory: {
    list: "/laboratory",
    orders: "/laboratory/orders",
    orderDetail: (id: string | number) => `/laboratory/orders/${id}`,
    critical: "/laboratory/critical",
  },

  imaging: {
    list: "/imaging",
    orders: "/imaging/orders",
    orderDetail: (id: string | number) => `/imaging/orders/${id}`,
    schedule: "/imaging/schedule",
    critical: "/imaging/critical",
  },

  pharmacy: {
    list: "/pharmacy",
    catalog: "/pharmacy/catalog",
    orders: "/pharmacy/orders",
    orderDetail: (id: string | number) => `/pharmacy/orders/${id}`,
    mar: "/pharmacy/mar",
  },

  inventory: {
    list: "/inventory",
    catalog: "/inventory/catalog",
    locations: "/inventory/locations",
    locationStock: (id: string | number) => `/inventory/locations/${id}`,
    vendors: "/inventory/vendors",
    transfers: "/inventory/transfers",
    transferDetail: (id: string | number) => `/inventory/transfers/${id}`,
    purchaseOrders: "/inventory/purchase-orders",
    stockDetail: (id: string | number) => `/inventory/stock/${id}`,
  },

  // Operational command center
  analytics: "/analytics",

  settings: "/settings",
} as const;
