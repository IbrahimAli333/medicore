"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { staffApi, type StaffListParams } from "@/lib/api/staff";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import {
  type Staff,
  type StaffAccountCreatePayload,
  type StaffCreatePayload,
  type StaffUpdatePayload,
} from "@/types/staff";

export const staffKeys = {
  all: (hospitalId?: string | null) => ["staff", hospitalId ?? "global"] as const,
  lists: (hospitalId?: string | null) => [...staffKeys.all(hospitalId), "list"] as const,
  list: (hospitalId: string | null | undefined, params?: StaffListParams) =>
    [...staffKeys.lists(hospitalId), params ?? {}] as const,
  detail: (hospitalId: string | null | undefined, id: string) =>
    [...staffKeys.all(hospitalId), "detail", id] as const,
};

function updateStaffInPage(page: Paginated<Staff> | undefined, staff: Staff) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === staff.id ? staff : item)),
  };
}

export function useStaff(params?: StaffListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: staffKeys.list(hospitalId, params),
    queryFn: () => staffApi.list(params),
  });
}

export function useStaffMember(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: staffKeys.detail(hospitalId, id),
    queryFn: () => staffApi.get(id),
    enabled: Boolean(id),
  });
}

export function useCreateStaffProfile() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: StaffCreatePayload) => staffApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: staffKeys.all(hospitalId) });
    },
  });
}

export function useCreateStaffAccount() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: StaffAccountCreatePayload) => staffApi.createAccount(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: staffKeys.all(hospitalId) });
    },
  });
}

export function useUpdateStaff() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: StaffUpdatePayload }) =>
      staffApi.update(id, payload),
    onMutate: async ({ id, payload }) => {
      await queryClient.cancelQueries({ queryKey: staffKeys.all(hospitalId) });
      const previous = queryClient.getQueriesData<Paginated<Staff>>({
        queryKey: staffKeys.lists(hospitalId),
      });
      queryClient.setQueriesData<Paginated<Staff>>(
        { queryKey: staffKeys.lists(hospitalId) },
        (page) => {
          if (!page) return page;
          return {
            ...page,
            data: page.data.map((item) =>
              item.id === id
                ? {
                    ...item,
                    departmentId:
                      "department_id" in payload
                        ? payload.department_id ?? undefined
                        : item.departmentId,
                    title:
                      "specialization" in payload
                        ? payload.specialization ?? undefined
                        : item.title,
                    phone:
                      "phone" in payload ? payload.phone ?? undefined : item.phone,
                    hireDate: payload.hire_date ?? item.hireDate,
                    status: payload.status ?? item.status,
                  }
                : item,
            ),
          };
        },
      );
      return { previous };
    },
    onError: (_error, _variables, context) => {
      context?.previous.forEach(([key, data]) => queryClient.setQueryData(key, data));
    },
    onSuccess: (staff) => {
      queryClient.setQueriesData<Paginated<Staff>>(
        { queryKey: staffKeys.lists(hospitalId) },
        (page) => updateStaffInPage(page, staff),
      );
      queryClient.setQueryData(staffKeys.detail(hospitalId, staff.id), staff);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: staffKeys.all(hospitalId) });
    },
  });
}

export function useDeleteStaff() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => staffApi.remove(id),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: staffKeys.all(hospitalId) });
      const previous = queryClient.getQueriesData<Paginated<Staff>>({
        queryKey: staffKeys.lists(hospitalId),
      });
      queryClient.setQueriesData<Paginated<Staff>>(
        { queryKey: staffKeys.lists(hospitalId) },
        (page) =>
          page
            ? {
                ...page,
                total: Math.max(0, page.total - 1),
                data: page.data.filter((item) => item.id !== id),
              }
            : page,
      );
      return { previous };
    },
    onError: (_error, _id, context) => {
      context?.previous.forEach(([key, data]) => queryClient.setQueryData(key, data));
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: staffKeys.all(hospitalId) });
    },
  });
}
