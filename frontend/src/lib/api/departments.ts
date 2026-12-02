import { type ListParams, type Paginated } from "@/types/common";
import {
  type Department,
  type DepartmentCreatePayload,
  type DepartmentStatus,
  type DepartmentUpdatePayload,
} from "@/types/department";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type DepartmentDto = components["schemas"]["DepartmentRead"];
type DepartmentPageDto = components["schemas"]["Page_DepartmentRead_"];

const DEPARTMENT_LIST_MAX_LIMIT = 200;

export interface DepartmentListParams extends ListParams {
  status?: DepartmentStatus | "all";
  includeDeleted?: boolean;
}

function clampBackendLimit(limit: number): number {
  return Math.min(limit, DEPARTMENT_LIST_MAX_LIMIT);
}

function pageToBackendParams(params?: DepartmentListParams) {
  const page = params?.page ?? 1;
  const pageSize = clampBackendLimit(params?.pageSize ?? 25);
  const status = params?.status;
  const filters = {
    q: params?.search || params?.q || undefined,
    is_active:
      status === "active" ? true : status === "paused" ? false : undefined,
    include_deleted: params?.includeDeleted || status === "archived" || undefined,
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

function toDepartment(dto: DepartmentDto): Department {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    description: dto.description ?? undefined,
    status: dto.is_deleted ? "archived" : dto.is_active ? "active" : "paused",
    careSetting: dto.care_setting ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    isActive: dto.is_active,
    isDeleted: dto.is_deleted,
  };
}

function toPaginated(page: DepartmentPageDto): Paginated<Department> {
  return {
    data: page.items.map(toDepartment),
    page: page.page,
    pageSize: page.page_size,
    total: page.total,
    hasNext: page.has_next,
  };
}

export const departmentsApi = {
  list: async (params?: DepartmentListParams) => {
    const page = await apiGet<DepartmentPageDto>(endpoints.departments.list, {
      params: pageToBackendParams(params),
    });
    return toPaginated(page);
  },

  get: async (id: string | number) =>
    toDepartment(await apiGet<DepartmentDto>(endpoints.departments.get(id))),

  create: (payload: DepartmentCreatePayload) =>
    apiPost<DepartmentDto, DepartmentCreatePayload>(
      endpoints.departments.create,
      payload,
    ).then(toDepartment),

  update: (id: string | number, payload: DepartmentUpdatePayload) =>
    apiPatch<DepartmentDto, DepartmentUpdatePayload>(
      endpoints.departments.update(id),
      payload,
    ).then(toDepartment),

  remove: (id: string | number) =>
    apiDelete<DepartmentDto>(endpoints.departments.delete(id)).then(toDepartment),
};
