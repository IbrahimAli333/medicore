"use client";

import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { authApi, type ChangePasswordPayload, type LoginPayload, type SessionUser } from "@/lib/api/auth";
import { hospitalsApi } from "@/lib/api/hospitals";
import { routes } from "@/config/routes";
import { defaultLanding } from "@/lib/auth/role-profiles";
import {
  changePasswordPath,
  consumeExplicitLogout,
  markExplicitLogout,
  postLoginPath,
} from "@/lib/auth/return-route";
import { useAuthStore } from "@/store/auth-store";
import { hasActiveHospitalMembership, useHospitalStore } from "@/store/hospital-store";

export const SESSION_KEY = ["auth", "me"] as const;

function scopeUserRole(user: SessionUser, role: SessionUser["role"]): SessionUser {
  return { ...user, role };
}

function clearClientSession(queryClient: QueryClient): void {
  useHospitalStore.getState().clear();
  useAuthStore.getState().clear();
  queryClient.clear();
}

export function useSession(options?: { enabled?: boolean }) {
  const setUser = useAuthStore((s) => s.setUser);
  const qc = useQueryClient();
  return useQuery<SessionUser>({
    queryKey: SESSION_KEY,
    queryFn: async () => {
      const user = await authApi.me();
      const currentHospital = useHospitalStore.getState().current;
      let scopedUser = scopeUserRole(user, null);
      if (currentHospital && hasActiveHospitalMembership(currentHospital)) {
        scopedUser = scopeUserRole(user, currentHospital.role);
      }
      setUser(scopedUser);
      return scopedUser;
    },
    enabled: options?.enabled ?? true,
    staleTime: 60_000,
    retry: false,
    throwOnError: false,
    meta: {
      onUnauthorized: () => {
        clearClientSession(qc);
      },
    },
  });
}

async function syncSelectedHospital(user: SessionUser, qc: QueryClient): Promise<SessionUser> {
  let scopedUser = scopeUserRole(user, null);
  try {
    const hospitals = await hospitalsApi.listMine();
    qc.setQueryData(["me", "hospitals"], hospitals);
    useHospitalStore.getState().setAvailable(hospitals);
    const activeHospitals = hospitals.filter(hasActiveHospitalMembership);
    const selectedHospital =
      activeHospitals.find((hospital) => hospital.isDefault) ?? activeHospitals[0] ?? null;
    useHospitalStore.getState().setCurrent(selectedHospital);
    scopedUser = scopeUserRole(user, selectedHospital?.role ?? null);
  } catch {
    useHospitalStore.getState().clear();
  }
  useAuthStore.getState().setUser(scopedUser);
  qc.setQueryData(SESSION_KEY, scopedUser);
  return scopedUser;
}

export function useLogin() {
  const router = useRouter();
  const qc = useQueryClient();
  const setUser = useAuthStore((s) => s.setUser);

  return useMutation({
    mutationFn: (payload: LoginPayload) => authApi.login(payload),
    onSuccess: async (data) => {
      const user = data.user;
      setUser(user);
      qc.setQueryData(SESSION_KEY, user);
      const next = requestedNextPath();
      const afterExplicitLogout =
        typeof window !== "undefined" && consumeExplicitLogout(window.sessionStorage);
      if (user.mustChangePassword) {
        // The API refuses every workspace call until the temporary password is replaced.
        router.push(changePasswordPath(afterExplicitLogout ? null : next));
        return;
      }
      router.push(await landingPath(user, qc, next, afterExplicitLogout));
    },
  });
}

function requestedNextPath(): string | null {
  return typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get("next");
}

async function landingPath(
  user: SessionUser,
  qc: QueryClient,
  next: string | null,
  afterExplicitLogout: boolean,
): Promise<string> {
  const scopedUser = await syncSelectedHospital(user, qc);
  const landingRole = scopedUser.role;
  const fallback = landingRole ? defaultLanding(landingRole) : routes.dashboard;
  return postLoginPath({ requestedPath: next, fallback, afterExplicitLogout });
}

export function useChangePassword() {
  const router = useRouter();
  const qc = useQueryClient();
  const setUser = useAuthStore((s) => s.setUser);

  return useMutation({
    mutationFn: (payload: ChangePasswordPayload) => authApi.changePassword(payload),
    onSuccess: async (user) => {
      setUser(user);
      qc.setQueryData(SESSION_KEY, user);
      router.push(await landingPath(user, qc, requestedNextPath(), false));
    },
  });
}

export function useLogout() {
  const router = useRouter();
  const qc = useQueryClient();

  return useMutation({
    mutationFn: () => authApi.logout(),
    onMutate: () => {
      if (typeof window !== "undefined") markExplicitLogout(window.sessionStorage);
    },
    onSettled: () => {
      clearClientSession(qc);
      router.push(routes.login);
    },
  });
}
