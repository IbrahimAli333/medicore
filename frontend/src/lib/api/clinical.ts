import { type ID, type ListParams } from "@/types/common";
import {
  type CarePlan,
  type CarePlanGoalStatus,
  type CarePlanPayload,
  type CarePlanProgressPayload,
  type CarePlanStatus,
  type ClinicalChart,
  type ClinicalDashboard,
  type ClinicalNote,
  type ClinicalNoteAddendum,
  type ClinicalNoteAddendumPayload,
  type ClinicalNoteAmendPayload,
  type ClinicalNotePayload,
  type ClinicalNoteStatus,
  type ClinicalNoteType,
  type ClinicalOrder,
  type ClinicalOrderActionPayload,
  type ClinicalOrderPayload,
  type ClinicalOrderStatus,
  type ClinicalOrderType,
  type ClinicalPriority,
  type DischargeDisposition,
  type DischargeSummary,
  type DischargeSummaryPayload,
} from "@/types/clinical";

import { apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

interface ClinicalListParams extends ListParams {
  patientId?: ID;
  visitId?: ID;
  admissionId?: ID;
  status?: string;
}

export interface ClinicalNoteListParams extends ClinicalListParams {
  noteType?: ClinicalNoteType;
  authorId?: ID;
  unsignedOnly?: boolean;
}

export interface ClinicalOrderListParams extends ClinicalListParams {
  orderType?: ClinicalOrderType;
  consultationOnly?: boolean;
}

export interface CarePlanListParams extends ListParams {
  patientId?: ID;
  admissionId?: ID;
  status?: CarePlanStatus;
}

type UserDto = components["schemas"]["ClinicalUserRead"];
type PatientDto = components["schemas"]["ClinicalPatientRead"];
type DepartmentDto = components["schemas"]["ClinicalDepartmentRead"];
type NoteDto = components["schemas"]["ClinicalNoteRead"];
type AddendumDto = components["schemas"]["ClinicalNoteAddendumRead"];
type OrderDto = components["schemas"]["ClinicalOrderRead"];
type CarePlanDto = components["schemas"]["CarePlanRead"];
type DischargeDto = components["schemas"]["DischargeSummaryRead"];
type ChartDto = components["schemas"]["ClinicalChartRead"];
type DashboardDto = components["schemas"]["ClinicalDashboardRead"];

function user(dto?: UserDto | null) {
  return dto ? { id: dto.id, fullName: dto.full_name, role: dto.role } : undefined;
}

function patient(dto: PatientDto) {
  return {
    id: dto.id,
    mrn: dto.medical_record_number,
    firstName: dto.first_name,
    middleName: dto.middle_name ?? undefined,
    lastName: dto.last_name,
    dateOfBirth: dto.date_of_birth ?? undefined,
    gender: dto.gender ?? undefined,
    allergies: dto.allergies ?? undefined,
  };
}

function department(dto?: DepartmentDto | null) {
  return dto ? { id: dto.id, code: dto.code, name: dto.name } : undefined;
}

function noteType(value: string): ClinicalNoteType {
  if (
    value === "nurse_note" ||
    value === "soap" ||
    value === "progress" ||
    value === "admission" ||
    value === "discharge_summary" ||
    value === "operative_procedure" ||
    value === "consultation" ||
    value === "care_plan"
  ) {
    return value;
  }
  return "doctor_note";
}

function noteStatus(value: string): ClinicalNoteStatus {
  if (value === "signed" || value === "amended" || value === "archived") return value;
  return "draft";
}

function orderType(value: string): ClinicalOrderType {
  if (
    value === "laboratory" ||
    value === "imaging" ||
    value === "nursing" ||
    value === "diet_activity" ||
    value === "consultation"
  ) {
    return value;
  }
  return "medication";
}

function orderStatus(value: string): ClinicalOrderStatus {
  if (value === "acknowledged" || value === "in_progress" || value === "completed" || value === "cancelled") return value;
  return "ordered";
}

function priority(value: string): ClinicalPriority {
  if (value === "urgent" || value === "stat") return value;
  return "routine";
}

function carePlanStatus(value: string): CarePlanStatus {
  if (value === "active" || value === "completed" || value === "cancelled" || value === "archived") return value;
  return "draft";
}

function goalStatus(value: string): CarePlanGoalStatus {
  if (value === "met" || value === "not_met" || value === "cancelled") return value;
  return "active";
}

function disposition(value: string): DischargeDisposition {
  if (value === "transfer" || value === "deceased" || value === "rehab" || value === "nursing_facility") return value;
  return "home";
}

function mapAddendum(dto: AddendumDto): ClinicalNoteAddendum {
  return {
    id: dto.id,
    noteId: dto.note_id,
    authorId: dto.author_id,
    content: dto.content,
    signedAt: dto.signed_at ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    author: user(dto.author),
  };
}

function mapNote(dto: NoteDto): ClinicalNote {
  return {
    id: dto.id,
    noteNumber: dto.note_number,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    admissionId: dto.admission_id ?? undefined,
    wardId: dto.ward_id ?? undefined,
    bedId: dto.bed_id ?? undefined,
    authorId: dto.author_id,
    authorStaffProfileId: dto.author_staff_profile_id ?? undefined,
    noteType: noteType(dto.note_type),
    status: noteStatus(dto.status),
    title: dto.title,
    body: dto.body ?? undefined,
    subjective: dto.subjective ?? undefined,
    objective: dto.objective ?? undefined,
    assessment: dto.assessment ?? undefined,
    plan: dto.plan ?? undefined,
    isCritical: dto.is_critical,
    attachments: dto.attachments_json ?? undefined,
    references: dto.references_json ?? undefined,
    signedById: dto.signed_by_id ?? undefined,
    signedAt: dto.signed_at ?? undefined,
    amendedById: dto.amended_by_id ?? undefined,
    amendedAt: dto.amended_at ?? undefined,
    archivedById: dto.archived_by_id ?? undefined,
    archivedAt: dto.archived_at ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    author: user(dto.author),
    signedBy: user(dto.signed_by),
    addenda: (dto.addenda ?? []).map(mapAddendum),
    revisions: (dto.revisions ?? []).map((revision) => ({
      id: revision.id,
      noteId: revision.note_id,
      actorId: revision.actor_id ?? undefined,
      action: revision.action,
      previousStatus: revision.previous_status ?? undefined,
      newStatus: revision.new_status ?? undefined,
      reason: revision.reason ?? undefined,
      snapshot: revision.snapshot_json ?? undefined,
      createdAt: revision.created_at,
    })),
    limitedView: Boolean(dto.limited_view),
  };
}

function mapOrder(dto: OrderDto): ClinicalOrder {
  return {
    id: dto.id,
    orderNumber: dto.order_number,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    admissionId: dto.admission_id ?? undefined,
    orderingProviderId: dto.ordering_provider_id,
    orderType: orderType(dto.order_type),
    status: orderStatus(dto.status),
    priority: priority(dto.priority),
    title: dto.title,
    instructions: dto.instructions ?? undefined,
    clinicalIndication: dto.clinical_indication ?? undefined,
    targetDepartmentId: dto.target_department_id ?? undefined,
    assignedToId: dto.assigned_to_id ?? undefined,
    assignedStaffProfileId: dto.assigned_staff_profile_id ?? undefined,
    dueAt: dto.due_at ?? undefined,
    acknowledgedById: dto.acknowledged_by_id ?? undefined,
    acknowledgedAt: dto.acknowledged_at ?? undefined,
    startedById: dto.started_by_id ?? undefined,
    startedAt: dto.started_at ?? undefined,
    completedById: dto.completed_by_id ?? undefined,
    completedAt: dto.completed_at ?? undefined,
    cancelledById: dto.cancelled_by_id ?? undefined,
    cancelledAt: dto.cancelled_at ?? undefined,
    cancelReason: dto.cancel_reason ?? undefined,
    linkedMedicationOrderId: dto.linked_medication_order_id ?? undefined,
    linkedLabOrderId: dto.linked_lab_order_id ?? undefined,
    linkedImagingOrderId: dto.linked_imaging_order_id ?? undefined,
    linkedInpatientTaskId: dto.linked_inpatient_task_id ?? undefined,
    references: dto.references_json ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    orderingProvider: user(dto.ordering_provider),
    targetDepartment: department(dto.target_department),
    limitedView: Boolean(dto.limited_view),
  };
}

function mapCarePlan(dto: CarePlanDto): CarePlan {
  return {
    id: dto.id,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    admissionId: dto.admission_id ?? undefined,
    title: dto.title,
    diagnosis: dto.diagnosis ?? undefined,
    summary: dto.summary ?? undefined,
    status: carePlanStatus(dto.status),
    assignedToId: dto.assigned_to_id ?? undefined,
    assignedStaffProfileId: dto.assigned_staff_profile_id ?? undefined,
    nextReassessmentAt: dto.next_reassessment_at ?? undefined,
    lastReassessedAt: dto.last_reassessed_at ?? undefined,
    completedAt: dto.completed_at ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdById: dto.created_by_id ?? undefined,
    updatedById: dto.updated_by_id ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    goals: (dto.goals ?? []).map((goal) => ({
      id: goal.id,
      carePlanId: goal.care_plan_id,
      description: goal.description,
      targetDate: goal.target_date ?? undefined,
      status: goalStatus(goal.status),
      createdById: goal.created_by_id ?? undefined,
      createdAt: goal.created_at,
      updatedAt: goal.updated_at,
    })),
    interventions: (dto.interventions ?? []).map((intervention) => ({
      id: intervention.id,
      carePlanId: intervention.care_plan_id,
      goalId: intervention.goal_id ?? undefined,
      description: intervention.description,
      frequency: intervention.frequency ?? undefined,
      assignedToId: intervention.assigned_to_id ?? undefined,
      status: goalStatus(intervention.status),
      dueAt: intervention.due_at ?? undefined,
      createdById: intervention.created_by_id ?? undefined,
      createdAt: intervention.created_at,
      updatedAt: intervention.updated_at,
    })),
    progressEntries: (dto.progress_entries ?? []).map((entry) => ({
      id: entry.id,
      carePlanId: entry.care_plan_id,
      goalId: entry.goal_id ?? undefined,
      interventionId: entry.intervention_id ?? undefined,
      authorId: entry.author_id,
      progressNote: entry.progress_note,
      status: entry.status ?? undefined,
      createdAt: entry.created_at,
      author: user(entry.author),
    })),
    limitedView: Boolean(dto.limited_view),
  };
}

function mapDischarge(dto: DischargeDto): DischargeSummary {
  return {
    id: dto.id,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    admissionId: dto.admission_id ?? undefined,
    noteId: dto.note_id ?? undefined,
    status: noteStatus(dto.status),
    disposition: disposition(dto.disposition),
    summary: dto.summary ?? undefined,
    dischargeInstructions: dto.discharge_instructions ?? undefined,
    followUpPlan: dto.follow_up_plan ?? undefined,
    medicationReconciliation: dto.medication_reconciliation ?? undefined,
    preparedById: dto.prepared_by_id,
    signedById: dto.signed_by_id ?? undefined,
    signedAt: dto.signed_at ?? undefined,
    archivedById: dto.archived_by_id ?? undefined,
    archivedAt: dto.archived_at ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    preparedBy: user(dto.prepared_by),
    signedBy: user(dto.signed_by),
    limitedView: Boolean(dto.limited_view),
  };
}

function notePayload(payload: ClinicalNotePayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    admission_id: payload.admissionId,
    note_type: payload.noteType,
    title: payload.title,
    body: payload.body,
    subjective: payload.subjective,
    objective: payload.objective,
    assessment: payload.assessment,
    plan: payload.plan,
    is_critical: payload.isCritical ?? false,
    attachments: payload.attachments,
    references: payload.references,
    metadata: payload.metadata,
  };
}

function orderPayload(payload: ClinicalOrderPayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    admission_id: payload.admissionId,
    order_type: payload.orderType,
    priority: payload.priority ?? "routine",
    title: payload.title,
    instructions: payload.instructions,
    clinical_indication: payload.clinicalIndication,
    target_department_id: payload.targetDepartmentId,
    assigned_to_id: payload.assignedToId,
    assigned_staff_profile_id: payload.assignedStaffProfileId,
    due_at: payload.dueAt,
    linked_medication_order_id: payload.linkedMedicationOrderId,
    linked_lab_order_id: payload.linkedLabOrderId,
    linked_imaging_order_id: payload.linkedImagingOrderId,
    linked_inpatient_task_id: payload.linkedInpatientTaskId,
    imaging_order: payload.imagingOrder
      ? {
          modality: payload.imagingOrder.modality,
          priority: payload.imagingOrder.priority,
          body_part: payload.imagingOrder.bodyPart,
          study_description: payload.imagingOrder.studyDescription,
          clinical_indication: payload.imagingOrder.clinicalIndication,
        }
      : undefined,
    references: payload.references,
    metadata: payload.metadata,
  };
}

function carePlanPayload(payload: CarePlanPayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    admission_id: payload.admissionId,
    title: payload.title,
    diagnosis: payload.diagnosis,
    summary: payload.summary,
    status: payload.status ?? "active",
    assigned_to_id: payload.assignedToId,
    assigned_staff_profile_id: payload.assignedStaffProfileId,
    next_reassessment_at: payload.nextReassessmentAt,
    goals: (payload.goals ?? []).map((goal) => ({
      description: goal.description,
      target_date: goal.targetDate,
      status: goal.status ?? "active",
    })),
    interventions: (payload.interventions ?? []).map((intervention) => ({
      goal_id: intervention.goalId,
      description: intervention.description,
      frequency: intervention.frequency,
      assigned_to_id: intervention.assignedToId,
      due_at: intervention.dueAt,
      status: intervention.status ?? "active",
    })),
    metadata: payload.metadata,
  };
}

function dischargePayload(payload: DischargeSummaryPayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    admission_id: payload.admissionId,
    note_id: payload.noteId,
    disposition: payload.disposition,
    summary: payload.summary,
    discharge_instructions: payload.dischargeInstructions,
    follow_up_plan: payload.followUpPlan,
    medication_reconciliation: payload.medicationReconciliation,
  };
}

function params(input?: object) {
  if (!input) return {};
  return Object.fromEntries(
    Object.entries(input as Record<string, unknown>)
      .map(([key, value]) => [key.replace(/[A-Z]/g, (match) => `_${match.toLowerCase()}`), value])
      .filter(([, value]) => value !== undefined && value !== ""),
  );
}

export const clinicalApi = {
  async dashboard(): Promise<ClinicalDashboard> {
    const dto = await apiGet<DashboardDto>(endpoints.clinical.dashboard);
    return {
      unsignedNotes: dto.unsigned_notes,
      activeOrders: dto.active_orders,
      consultRequests: dto.consult_requests,
      dischargePlanning: dto.discharge_planning,
      amendedNotes: dto.amended_notes,
      overdueCarePlans: dto.overdue_care_plans,
    };
  },
  async patientChart(patientId: ID): Promise<ClinicalChart> {
    const dto = await apiGet<ChartDto>(endpoints.clinical.patientChart(patientId));
    return {
      patient: patient(dto.patient),
      notes: dto.notes.map(mapNote),
      orders: dto.orders.map(mapOrder),
      carePlans: dto.care_plans.map(mapCarePlan),
      dischargeSummaries: dto.discharge_summaries.map(mapDischarge),
      timeline: dto.timeline.map((item) => ({
        id: item.id,
        itemType: item.item_type,
        status: item.status,
        title: item.title,
        occurredAt: item.occurred_at,
        authorName: item.author_name ?? undefined,
        priority: item.priority ?? undefined,
        metadata: item.metadata ?? undefined,
      })),
    };
  },
  async listNotes(input?: ClinicalNoteListParams): Promise<ClinicalNote[]> {
    const dto = await apiGet<NoteDto[]>(endpoints.clinical.notes, { params: params(input) });
    return dto.map(mapNote);
  },
  async createNote(payload: ClinicalNotePayload): Promise<ClinicalNote> {
    return mapNote(await apiPost<NoteDto>(endpoints.clinical.notes, notePayload(payload)));
  },
  async updateNote(id: ID, payload: Partial<ClinicalNotePayload>): Promise<ClinicalNote> {
    return mapNote(await apiPatch<NoteDto>(endpoints.clinical.note(id), notePayload(payload as ClinicalNotePayload)));
  },
  async signNote(id: ID): Promise<ClinicalNote> {
    return mapNote(await apiPost<NoteDto>(endpoints.clinical.signNote(id), {}));
  },
  async amendNote(id: ID, payload: ClinicalNoteAmendPayload): Promise<ClinicalNote> {
    return mapNote(await apiPost<NoteDto>(endpoints.clinical.amendNote(id), payload));
  },
  async addAddendum(id: ID, payload: ClinicalNoteAddendumPayload): Promise<ClinicalNoteAddendum> {
    return mapAddendum(
      await apiPost<AddendumDto>(endpoints.clinical.addenda(id), {
        content: payload.content,
        sign_immediately: payload.signImmediately ?? true,
        metadata: payload.metadata,
      }),
    );
  },
  async archiveNote(id: ID): Promise<ClinicalNote> {
    return mapNote(await apiPost<NoteDto>(endpoints.clinical.archiveNote(id), {}));
  },
  async listOrders(input?: ClinicalOrderListParams): Promise<ClinicalOrder[]> {
    const dto = await apiGet<OrderDto[]>(endpoints.clinical.orders, { params: params(input) });
    return dto.map(mapOrder);
  },
  async orderQueue(input?: ListParams): Promise<ClinicalOrder[]> {
    const dto = await apiGet<OrderDto[]>(endpoints.clinical.orderQueue, { params: params(input) });
    return dto.map(mapOrder);
  },
  async consultationQueue(input?: ListParams): Promise<ClinicalOrder[]> {
    const dto = await apiGet<OrderDto[]>(endpoints.clinical.consultationQueue, { params: params(input) });
    return dto.map(mapOrder);
  },
  async createOrder(payload: ClinicalOrderPayload): Promise<ClinicalOrder> {
    return mapOrder(await apiPost<OrderDto>(endpoints.clinical.orders, orderPayload(payload)));
  },
  async orderAction(id: ID, action: "acknowledge" | "start" | "complete" | "cancel", payload: ClinicalOrderActionPayload = {}): Promise<ClinicalOrder> {
    const endpoint = {
      acknowledge: endpoints.clinical.acknowledgeOrder,
      start: endpoints.clinical.startOrder,
      complete: endpoints.clinical.completeOrder,
      cancel: endpoints.clinical.cancelOrder,
    }[action](id);
    return mapOrder(await apiPost<OrderDto>(endpoint, { notes: payload.notes, cancel_reason: payload.cancelReason }));
  },
  async listCarePlans(input?: CarePlanListParams): Promise<CarePlan[]> {
    const dto = await apiGet<CarePlanDto[]>(endpoints.clinical.carePlans, { params: params(input) });
    return dto.map(mapCarePlan);
  },
  async createCarePlan(payload: CarePlanPayload): Promise<CarePlan> {
    return mapCarePlan(await apiPost<CarePlanDto>(endpoints.clinical.carePlans, carePlanPayload(payload)));
  },
  async updateCarePlan(id: ID, payload: Partial<CarePlanPayload>): Promise<CarePlan> {
    return mapCarePlan(await apiPatch<CarePlanDto>(endpoints.clinical.carePlan(id), carePlanPayload(payload as CarePlanPayload)));
  },
  async addCarePlanProgress(id: ID, payload: CarePlanProgressPayload): Promise<CarePlan> {
    return mapCarePlan(
      await apiPost<CarePlanDto>(endpoints.clinical.carePlanProgress(id), {
        goal_id: payload.goalId,
        intervention_id: payload.interventionId,
        progress_note: payload.progressNote,
        status: payload.status,
      }),
    );
  },
  async listDischargeSummaries(input?: CarePlanListParams): Promise<DischargeSummary[]> {
    const dto = await apiGet<DischargeDto[]>(endpoints.clinical.dischargeSummaries, { params: params(input) });
    return dto.map(mapDischarge);
  },
  async createDischargeSummary(payload: DischargeSummaryPayload): Promise<DischargeSummary> {
    return mapDischarge(await apiPost<DischargeDto>(endpoints.clinical.dischargeSummaries, dischargePayload(payload)));
  },
  async updateDischargeSummary(id: ID, payload: Partial<DischargeSummaryPayload>): Promise<DischargeSummary> {
    return mapDischarge(await apiPatch<DischargeDto>(endpoints.clinical.dischargeSummary(id), dischargePayload(payload as DischargeSummaryPayload)));
  },
  async signDischargeSummary(id: ID): Promise<DischargeSummary> {
    return mapDischarge(await apiPost<DischargeDto>(endpoints.clinical.signDischargeSummary(id), {}));
  },
};
