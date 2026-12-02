import { type Role } from "@/lib/constants/roles";

import { apiClient, apiGet, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface LoginPayload {
  email: string;
  password: string;
}

export interface SessionUser {
  id: string;
  name: string;
  email: string;
  role: Role | null;
  globalRole: Role;
  mfaEnabled: boolean;
  /** Set on new accounts and admin resets; the workspace stays locked until it is cleared. */
  mustChangePassword?: boolean;
}

export interface ChangePasswordPayload {
  currentPassword: string;
  newPassword: string;
}

export interface LoginResponse {
  user: SessionUser;
}

type UserDto = components["schemas"]["UserRead"];

function mapUser(dto: UserDto): SessionUser {
  return {
    id: dto.id,
    name: dto.full_name,
    email: dto.email,
    role: null,
    globalRole: dto.role,
    mfaEnabled: false,
    mustChangePassword: dto.must_change_password ?? false,
  };
}

export const authApi = {
  login: async (payload: LoginPayload): Promise<LoginResponse> => {
    const body = new URLSearchParams();
    body.set("username", payload.email);
    body.set("password", payload.password);
    const response = await apiClient.post<UserDto>(endpoints.auth.login, body, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    return { user: mapUser(response.data) };
  },

  logout: () => apiPost<void>(endpoints.auth.logout),

  me: async () => mapUser(await apiGet<UserDto>(endpoints.auth.me)),

  changePassword: async (payload: ChangePasswordPayload) =>
    mapUser(
      await apiPost<UserDto>(endpoints.auth.changePassword, {
        current_password: payload.currentPassword,
        new_password: payload.newPassword,
      }),
    ),
};
