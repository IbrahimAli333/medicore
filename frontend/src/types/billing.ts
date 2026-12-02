import { type ID, type ISODateString } from "./common";

export type InvoiceStatus =
  | "draft"
  | "issued"
  | "partially_paid"
  | "paid"
  | "voided"
  | "refunded";

export type LineItemStatus = "active" | "voided";
export type PaymentStatus = "posted" | "voided" | "partially_refunded" | "refunded";
export type PaymentMethod =
  | "cash"
  | "card"
  | "bank_transfer"
  | "check"
  | "insurance_remittance"
  | "other";

export interface BillingLineItem {
  id: ID;
  invoiceId: ID;
  visitId: ID;
  serviceDate: ISODateString;
  serviceCode: string;
  cptCode?: string;
  description: string;
  revenueCategory?: string;
  serviceCatalogItemId?: ID;
  tariffPlanId?: ID;
  tariffRateId?: ID;
  catalogCodeSnapshot?: string;
  catalogNameSnapshot?: string;
  tariffCodeSnapshot?: string;
  tariffVersionSnapshot?: number;
  tariffEffectiveFromSnapshot?: ISODateString;
  quantity: number;
  unitPrice: number;
  totalAmount: number;
  insuranceResponsibilityAmount: number;
  patientResponsibilityAmount: number;
  status: LineItemStatus;
  isVoid: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface BillingLineItemPayload {
  visitId: ID;
  serviceDate: ISODateString;
  serviceCatalogItemId: ID;
  tariffPlanId: ID;
  quantity: number;
  insuranceResponsibilityAmount?: number;
  patientResponsibilityAmount?: number;
}

export interface BillingPriceOption {
  catalogItemId: ID;
  tariffPlanId: ID;
  tariffRateId: ID;
  catalogCode: string;
  catalogName: string;
  revenueCategory: string;
  tariffCode: string;
  tariffName: string;
  tariffVersion: number;
  tariffEffectiveFrom: ISODateString;
  tariffEffectiveTo?: ISODateString;
  currency: string;
  unitPrice: number;
}

export interface BillingPayment {
  id: ID;
  invoiceId: ID;
  patientId: ID;
  amount: number;
  refundedAmount: number;
  paymentMethod: PaymentMethod;
  paymentReference?: string;
  status: PaymentStatus;
  paidAt: ISODateString;
  voidedAt?: ISODateString;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface BillingPaymentPayload {
  amount: number;
  paymentMethod: PaymentMethod;
  paymentReference?: string;
  paidAt?: ISODateString;
  notes?: string;
}

export interface BillingInvoice {
  id: ID;
  invoiceNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  visitId: ID;
  visitReference?: string;
  visitType?: string;
  appointmentId?: ID;
  insuranceClaimId?: ID;
  claimNumber?: string;
  claimStatus?: string;
  status: InvoiceStatus;
  issueDate: ISODateString;
  dueDate?: ISODateString;
  subtotalAmount: number;
  insuranceResponsibilityAmount: number;
  patientResponsibilityAmount: number;
  paidAmount: number;
  refundedAmount: number;
  balanceAmount: number;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  lineItems: BillingLineItem[];
  payments: BillingPayment[];
}

export interface BillingInvoicePayload {
  patientId: ID;
  visitId: ID;
  appointmentId?: ID;
  insuranceClaimId?: ID;
  status?: InvoiceStatus;
  issueDate?: ISODateString;
  dueDate?: ISODateString;
  notes?: string;
  lineItems: BillingLineItemPayload[];
}

export interface BillingInvoiceFromVisitPayload {
  insuranceClaimId?: ID;
  dueDate?: ISODateString;
  notes?: string;
  lineItems: BillingLineItemPayload[];
}

export interface BillingDashboard {
  invoiceCount: number;
  outstandingBalance: number;
  patientBalance: number;
  insuranceResponsibility: number;
  paymentsCollected: number;
  refundsIssued: number;
  draftInvoices: number;
  issuedInvoices: number;
  partiallyPaidInvoices: number;
  paidInvoices: number;
  voidedInvoices: number;
  refundedInvoices: number;
  recentInvoices: BillingInvoice[];
}

export interface BillingAuditEvent {
  id: ID;
  actorId?: ID;
  actorName?: string;
  entityType: string;
  entityId?: string;
  action: string;
  patientId?: ID;
  invoiceId?: ID;
  paymentId?: ID;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
}
