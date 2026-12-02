"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  inpatientApi,
  type InpatientAdmissionListParams,
  type InpatientAuditListParams,
  type InpatientBedListParams,
  type InpatientRoomListParams,
  type InpatientTaskListParams,
  type InpatientTransferQueueParams,
  type InpatientVitalListParams,
  type InpatientWardListParams,
} from "@/lib/api/inpatient";
import { useHospitalStore } from "@/store/hospital-store";
import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type AdmitPatientPayload,
  type CareTeamAssignmentPayload,
  type DischargePatientPayload,
  type IcuEscalationPayload,
  type InpatientAdmission,
  type InpatientAdmissionPayload,
  type InpatientBed,
  type InpatientBedUpdatePayload,
  type InpatientSupplyUsagePayload,
  type InpatientTaskPayload,
  type InpatientVitalSignPayload,
  type TransferPatientPayload,
  type TransferRequestDecisionPayload,
  type TransferRequestPayload,
} from "@/types/inpatient";

export const inpatientKeys = {
  all: (hospitalId?: string | null) => ["inpatient", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null, params?: { wardId?: ID; departmentId?: ID }) =>
    [...inpatientKeys.all(hospitalId), "dashboard", params ?? {}] as const,
  bedBoard: (hospitalId?: string | null, params?: { wardId?: ID; departmentId?: ID }) =>
    [...inpatientKeys.all(hospitalId), "bed-board", params ?? {}] as const,
  wards: (hospitalId?: string | null) => [...inpatientKeys.all(hospitalId), "wards"] as const,
  wardList: (hospitalId: string | null | undefined, params?: InpatientWardListParams) =>
    [...inpatientKeys.wards(hospitalId), params ?? {}] as const,
  rooms: (hospitalId?: string | null) => [...inpatientKeys.all(hospitalId), "rooms"] as const,
  roomList: (hospitalId: string | null | undefined, params?: InpatientRoomListParams) =>
    [...inpatientKeys.rooms(hospitalId), params ?? {}] as const,
  beds: (hospitalId?: string | null) => [...inpatientKeys.all(hospitalId), "beds"] as const,
  bedList: (hospitalId: string | null | undefined, params?: InpatientBedListParams) =>
    [...inpatientKeys.beds(hospitalId), params ?? {}] as const,
  admissions: (hospitalId?: string | null) => [...inpatientKeys.all(hospitalId), "admissions"] as const,
  admissionList: (hospitalId: string | null | undefined, params?: InpatientAdmissionListParams) =>
    [...inpatientKeys.admissions(hospitalId), params ?? {}] as const,
  admissionDetail: (hospitalId: string | null | undefined, id: ID) =>
    [...inpatientKeys.admissions(hospitalId), "detail", id] as const,
  movements: (hospitalId: string | null | undefined, id: ID) =>
    [...inpatientKeys.admissionDetail(hospitalId, id), "movements"] as const,
  careTeam: (hospitalId: string | null | undefined, id: ID, activeOnly?: boolean) =>
    [...inpatientKeys.admissionDetail(hospitalId, id), "care-team", activeOnly ?? false] as const,
  transferQueue: (hospitalId: string | null | undefined, params?: InpatientTransferQueueParams) =>
    [...inpatientKeys.all(hospitalId), "transfer-queue", params ?? {}] as const,
  dischargeQueue: (hospitalId: string | null | undefined, params?: ListParams) =>
    [...inpatientKeys.all(hospitalId), "discharge-queue", params ?? {}] as const,
  medicationQueue: (hospitalId: string | null | undefined, params?: ListParams & { admissionId?: ID; dueBefore?: string }) =>
    [...inpatientKeys.all(hospitalId), "medication-queue", params ?? {}] as const,
  taskQueue: (hospitalId: string | null | undefined, params?: InpatientTaskListParams) =>
    [...inpatientKeys.all(hospitalId), "task-queue", params ?? {}] as const,
  vitals: (hospitalId: string | null | undefined, params?: InpatientVitalListParams) =>
    [...inpatientKeys.all(hospitalId), "vitals", params ?? {}] as const,
  auditEvents: (hospitalId: string | null | undefined, params?: InpatientAuditListParams) =>
    [...inpatientKeys.all(hospitalId), "audit-events", params ?? {}] as const,
};

function updateAdmissionInPage(page: Paginated<InpatientAdmission> | undefined, admission: InpatientAdmission) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === admission.id ? admission : item)),
  };
}

function updateBedInPage(page: Paginated<InpatientBed> | undefined, bed: InpatientBed) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === bed.id ? bed : item)),
  };
}

function useInpatientInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateInpatient: () => queryClient.invalidateQueries({ queryKey: inpatientKeys.all(hospitalId) }),
    storeAdmission: (admission: InpatientAdmission) => {
      queryClient.setQueriesData<Paginated<InpatientAdmission>>(
        { queryKey: inpatientKeys.admissions(hospitalId) },
        (page) => updateAdmissionInPage(page, admission),
      );
      queryClient.setQueryData(inpatientKeys.admissionDetail(hospitalId, admission.id), admission);
      queryClient.invalidateQueries({ queryKey: inpatientKeys.all(hospitalId) });
    },
  };
}

export function useInpatientDashboard(params?: { wardId?: ID; departmentId?: ID }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.dashboard(hospitalId, params),
    queryFn: () => inpatientApi.dashboard(params),
  });
}

export function useInpatientBedBoard(params?: { wardId?: ID; departmentId?: ID }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.bedBoard(hospitalId, params),
    queryFn: () => inpatientApi.bedBoard(params),
  });
}

export function useInpatientWards(params?: InpatientWardListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.wardList(hospitalId, params),
    queryFn: () => inpatientApi.listWards(params),
  });
}

export function useInpatientRooms(params?: InpatientRoomListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.roomList(hospitalId, params),
    queryFn: () => inpatientApi.listRooms(params),
  });
}

export function useInpatientBeds(params?: InpatientBedListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.bedList(hospitalId, params),
    queryFn: () => inpatientApi.listBeds(params),
  });
}

export function useInpatientAdmissions(params?: InpatientAdmissionListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.admissionList(hospitalId, params),
    queryFn: () => inpatientApi.listAdmissions(params),
  });
}

export function useInpatientAdmission(id: ID) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.admissionDetail(hospitalId, id),
    queryFn: () => inpatientApi.getAdmission(id),
    enabled: Boolean(id),
  });
}

export function useCreateInpatientAdmission() {
  const { hospitalId, queryClient, storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: (payload: InpatientAdmissionPayload) => inpatientApi.createAdmission(payload),
    onSuccess: (admission) => {
      queryClient.invalidateQueries({ queryKey: inpatientKeys.admissions(hospitalId) });
      storeAdmission(admission);
    },
  });
}

export function useAdmitInpatientAdmission() {
  const { storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: AdmitPatientPayload }) => inpatientApi.admit(id, payload),
    onSuccess: storeAdmission,
  });
}

export function useTransferInpatientAdmission() {
  const { storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: TransferPatientPayload }) => inpatientApi.transfer(id, payload),
    onSuccess: storeAdmission,
  });
}

export function useDischargeInpatientAdmission() {
  const { storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: DischargePatientPayload }) => inpatientApi.discharge(id, payload),
    onSuccess: storeAdmission,
  });
}

export function useMarkInpatientDeceased() {
  const { storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: DischargePatientPayload }) => inpatientApi.markDeceased(id, payload),
    onSuccess: storeAdmission,
  });
}

export function useEscalateInpatientIcu() {
  const { storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: IcuEscalationPayload }) => inpatientApi.icuEscalate(id, payload),
    onSuccess: storeAdmission,
  });
}

export function useAdmissionMovements(admissionId: ID) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.movements(hospitalId, admissionId),
    queryFn: () => inpatientApi.listMovements(admissionId),
    enabled: Boolean(admissionId),
  });
}

export function useAdmissionCareTeam(admissionId: ID, activeOnly?: boolean) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.careTeam(hospitalId, admissionId, activeOnly),
    queryFn: () => inpatientApi.listCareTeam(admissionId, activeOnly),
    enabled: Boolean(admissionId),
  });
}

export function useAddAdmissionCareTeam() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ admissionId, payload }: { admissionId: ID; payload: CareTeamAssignmentPayload }) =>
      inpatientApi.addCareTeam(admissionId, payload),
    onSuccess: invalidateInpatient,
  });
}

export function useCreateInpatientTransferRequest() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ admissionId, payload }: { admissionId: ID; payload: TransferRequestPayload }) =>
      inpatientApi.createTransferRequest(admissionId, payload),
    onSuccess: invalidateInpatient,
  });
}

export function useInpatientTransferQueue(params?: InpatientTransferQueueParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.transferQueue(hospitalId, params),
    queryFn: () => inpatientApi.listTransferQueue(params),
  });
}

export function useInpatientDischargeQueue(params?: ListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.dischargeQueue(hospitalId, params),
    queryFn: () => inpatientApi.dischargeQueue(params),
  });
}

export function useCompleteInpatientTransferRequest() {
  const { storeAdmission } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: TransferRequestDecisionPayload }) =>
      inpatientApi.completeTransferRequest(id, payload),
    onSuccess: storeAdmission,
  });
}

export function useCancelInpatientTransferRequest() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: TransferRequestDecisionPayload }) =>
      inpatientApi.cancelTransferRequest(id, payload),
    onSuccess: invalidateInpatient,
  });
}

export function useInpatientMedicationQueue(params?: ListParams & { admissionId?: ID; dueBefore?: string }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.medicationQueue(hospitalId, params),
    queryFn: () => inpatientApi.medicationQueue(params),
  });
}

export function useInpatientTaskQueue(params?: InpatientTaskListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.taskQueue(hospitalId, params),
    queryFn: () => inpatientApi.taskQueue(params),
  });
}

export function useCreateInpatientTask() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: (payload: InpatientTaskPayload) => inpatientApi.createTask(payload),
    onSuccess: invalidateInpatient,
  });
}

export function useCompleteInpatientTask() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: (id: ID) => inpatientApi.completeTask(id),
    onSuccess: invalidateInpatient,
  });
}

export function useInpatientVitals(params?: InpatientVitalListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.vitals(hospitalId, params),
    queryFn: () => inpatientApi.listVitals(params),
  });
}

export function useCreateInpatientVital() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: (payload: InpatientVitalSignPayload) => inpatientApi.createVital(payload),
    onSuccess: invalidateInpatient,
  });
}

export function useConsumeInpatientSupply() {
  const { invalidateInpatient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ admissionId, payload }: { admissionId: ID; payload: InpatientSupplyUsagePayload }) =>
      inpatientApi.consumeSupply(admissionId, payload),
    onSuccess: invalidateInpatient,
  });
}

export function useUpdateInpatientBed() {
  const { hospitalId, queryClient } = useInpatientInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: InpatientBedUpdatePayload }) => inpatientApi.updateBed(id, payload),
    onSuccess: (bed) => {
      queryClient.setQueriesData<Paginated<InpatientBed>>(
        { queryKey: inpatientKeys.beds(hospitalId) },
        (page) => updateBedInPage(page, bed),
      );
      queryClient.invalidateQueries({ queryKey: inpatientKeys.all(hospitalId) });
    },
  });
}

export function useInpatientAuditEvents(params?: InpatientAuditListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inpatientKeys.auditEvents(hospitalId, params),
    queryFn: () => inpatientApi.listAuditEvents(params),
  });
}
