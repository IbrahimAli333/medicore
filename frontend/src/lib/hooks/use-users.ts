"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { usersApi } from "@/lib/api/users";
import { useHospitalStore } from "@/store/hospital-store";
import { type ListParams, type Paginated } from "@/types/common";
import { type User } from "@/types/user";

export const userKeys = {
  all: (hospitalId?: string | null) => ["users", hospitalId ?? "global"] as const,
  lists: (hospitalId?: string | null) => [...userKeys.all(hospitalId), "list"] as const,
  list: (hospitalId: string | null | undefined, params?: ListParams) =>
    [...userKeys.lists(hospitalId), params ?? {}] as const,
  detail: (hospitalId: string | null | undefined, id: string) =>
    [...userKeys.all(hospitalId), "detail", id] as const,
  loginFailures: (hospitalId: string | null | undefined, id: string) =>
    [...userKeys.all(hospitalId), "login-failures", id] as const,
};

function updateUserInPage(page: Paginated<User> | undefined, user: User) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === user.id ? user : item)),
  };
}

export function useUsers(params?: ListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: userKeys.list(hospitalId, params),
    queryFn: () => usersApi.list(params),
  });
}

export function useUser(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: userKeys.detail(hospitalId, id),
    queryFn: () => usersApi.get(id),
    enabled: Boolean(id),
  });
}

/** Callers render this only for roles with audit_logs.view; the API enforces it too. */
export function useUserLoginFailures(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: userKeys.loginFailures(hospitalId, id),
    queryFn: () => usersApi.loginFailures(id),
    enabled: Boolean(id),
  });
}

export function useUpdateUser() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<User> }) =>
      usersApi.update(id, payload),
    onSuccess: (user) => {
      queryClient.setQueriesData<Paginated<User>>(
        { queryKey: userKeys.lists(hospitalId) },
        (page) => updateUserInPage(page, user),
      );
      queryClient.setQueryData(userKeys.detail(hospitalId, user.id), user);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: userKeys.all(hospitalId) });
    },
  });
}
