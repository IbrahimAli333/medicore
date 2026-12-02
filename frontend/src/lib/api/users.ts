import { type ListParams, type Paginated } from "@/types/common";
import { type User, type UserCreatePayload } from "@/types/user";

import { apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type UserDto = components["schemas"]["UserRead"];
type UserCreateDto = components["schemas"]["UserCreate"];
type UserUpdateDto = components["schemas"]["UserUpdate"];
type LoginFailureDto = components["schemas"]["LoginFailureRead"];

export interface LoginFailure {
  id: string;
  occurredAt: string;
  reason: string;
  ipAddress: string | null;
  userAgent: string | null;
}

function toLoginFailure(dto: LoginFailureDto): LoginFailure {
  return {
    id: dto.id,
    occurredAt: dto.created_at,
    reason: dto.reason,
    ipAddress: dto.ip_address ?? null,
    userAgent: dto.user_agent ?? null,
  };
}

function toUser(dto: UserDto): User {
  return {
    id: dto.id,
    name: dto.full_name,
    email: dto.email,
    role: dto.role,
    status: dto.is_active ? "active" : "disabled",
    createdAt: dto.created_at,
    mfaEnabled: false,
  };
}

function pageToBackendParams(params?: ListParams) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 100;
  return {
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 100;
  const exactTotal = (page - 1) * pageSize + data.length;
  const totalIsEstimated = data.length === pageSize;
  return {
    data,
    page,
    pageSize,
    total: totalIsEstimated ? exactTotal + 1 : exactTotal,
    totalIsEstimated,
  };
}

export const usersApi = {
  list: async (params?: ListParams) => {
    const data = await apiGet<UserDto[]>(endpoints.users.list, {
      params: pageToBackendParams(params),
    });
    return toPaginated(data.map(toUser), params);
  },

  get: async (id: string | number) =>
    toUser(await apiGet<UserDto>(endpoints.users.get(id))),

  create: (payload: UserCreatePayload) =>
    apiPost<UserDto, UserCreateDto>(endpoints.users.list, payload).then(toUser),

  update: (id: string | number, payload: Partial<User>) =>
    apiPatch<UserDto, UserUpdateDto>(endpoints.users.update(id), {
      full_name: payload.name,
      role: payload.role,
      is_active: payload.status === undefined ? undefined : payload.status === "active",
    }).then(toUser),

  loginFailures: async (id: string | number, limit = 20) =>
    (
      await apiGet<LoginFailureDto[]>(endpoints.users.loginFailures(id), { params: { limit } })
    ).map(toLoginFailure),
};
