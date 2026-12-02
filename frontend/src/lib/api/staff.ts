import { type Role } from "@/lib/constants/roles";
import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type Staff,
  type StaffAccountCreatePayload,
  type StaffCreatePayload,
  type StaffUpdatePayload,
} from "@/types/staff";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type StaffProfileDto = components["schemas"]["StaffProfileRead"];
type StaffPageDto = components["schemas"]["Page_StaffProfileRead_"];
type StaffAccountCreateDto = components["schemas"]["StaffAccountCreate"];
type StaffCreateDto = components["schemas"]["StaffProfileCreate"];
type StaffUpdateDto = components["schemas"]["StaffProfileUpdate"];

const STAFF_LIST_MAX_LIMIT = 200;

export interface StaffListParams extends ListParams {
  role?: Role;
  departmentId?: ID;
  status?: Staff["status"];
  shiftStatus?: Staff["shiftStatus"];
}

function clampBackendLimit(limit: number): number {
  return Math.min(limit, STAFF_LIST_MAX_LIMIT);
}

function pageToBackendParams(params?: StaffListParams) {
  const page = params?.page ?? 1;
  const pageSize = clampBackendLimit(params?.pageSize ?? 25);
  const filters = {
    q: params?.search || params?.q || undefined,
    role: params?.role,
    department_id: params?.departmentId,
    status: params?.status,
  };
  if (
    (params?.skip !== undefined || params?.limit !== undefined) &&
    params.page === undefined &&
    params.pageSize === undefined
  ) {
    return {
      ...filters,
      skip: params.skip ?? 0,
      limit: clampBackendLimit(params.limit ?? 100),
    };
  }
  return {
    ...filters,
    page,
    page_size: pageSize,
  };
}

function splitName(fullName: string): { firstName: string; lastName: string } {
  const parts = fullName.trim().split(/\s+/);
  return {
    firstName: parts[0] ?? fullName,
    lastName: parts.slice(1).join(" "),
  };
}

function toStaffCreateDto(payload: StaffCreatePayload): StaffCreateDto {
  return {
    ...payload,
    is_active: payload.is_active ?? true,
  };
}

function toStaffAccountCreateDto(payload: StaffAccountCreatePayload): StaffAccountCreateDto {
  return {
    ...payload,
    profile: {
      ...payload.profile,
      is_active: payload.profile.is_active ?? true,
    },
  };
}

export function toStaff(dto: StaffProfileDto): Staff {
  const { firstName, lastName } = splitName(dto.user.full_name);
  return {
    id: dto.id,
    userId: dto.user_id,
    employeeId: dto.employee_id,
    firstName,
    lastName,
    email: dto.user.email,
    phone: dto.phone ?? undefined,
    role: dto.user.role,
    title: dto.title ?? dto.specialization ?? undefined,
    departmentId: dto.department_id ?? undefined,
    departmentName: dto.department?.name,
    specialties: dto.specialization ? [dto.specialization] : [],
    status: dto.is_active ? dto.status : "terminated",
    shiftStatus: "off",
    employmentType: "full_time",
    hireDate: dto.hire_date ?? dto.created_at,
  };
}

function toPaginated(page: StaffPageDto): Paginated<Staff> {
  return {
    data: page.items.map(toStaff),
    page: page.page,
    pageSize: page.page_size,
    total: page.total,
    hasNext: page.has_next,
  };
}

export const staffApi = {
  list: async (params?: StaffListParams) => {
    const page = await apiGet<StaffPageDto>(endpoints.staff.list, {
      params: pageToBackendParams(params),
    });
    return toPaginated(page);
  },

  get: async (id: string | number) =>
    toStaff(await apiGet<StaffProfileDto>(endpoints.staff.get(id))),

  create: (payload: StaffCreatePayload) =>
    apiPost<StaffProfileDto, StaffCreateDto>(endpoints.staff.create, toStaffCreateDto(payload)).then(toStaff),

  createAccount: (payload: StaffAccountCreatePayload) =>
    apiPost<StaffProfileDto, StaffAccountCreateDto>(
      endpoints.staff.createAccount,
      toStaffAccountCreateDto(payload),
    ).then(toStaff),

  update: (id: string | number, payload: StaffUpdatePayload) =>
    apiPatch<StaffProfileDto, StaffUpdateDto>(
      endpoints.staff.update(id),
      payload,
    ).then(toStaff),

  assignDepartment: (id: string | number, departmentId: ID) =>
    apiPatch<StaffProfileDto, { department_id: ID }>(endpoints.staff.update(id), {
      department_id: departmentId,
    }).then(toStaff),

  remove: (id: string | number) => apiDelete(endpoints.staff.get(id)),
};
