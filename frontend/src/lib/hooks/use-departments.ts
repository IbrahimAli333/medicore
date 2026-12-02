"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { departmentsApi, type DepartmentListParams } from "@/lib/api/departments";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import {
  type Department,
  type DepartmentCreatePayload,
  type DepartmentUpdatePayload,
} from "@/types/department";

export const departmentKeys = {
  all: (hospitalId?: string | null) => ["departments", hospitalId ?? "global"] as const,
  lists: (hospitalId?: string | null) => [...departmentKeys.all(hospitalId), "list"] as const,
  list: (hospitalId: string | null | undefined, params?: DepartmentListParams) =>
    [...departmentKeys.lists(hospitalId), params ?? {}] as const,
  detail: (hospitalId: string | null | undefined, id: string) =>
    [...departmentKeys.all(hospitalId), "detail", id] as const,
};

function updateDepartmentInPage(
  page: Paginated<Department> | undefined,
  department: Department,
) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === department.id ? department : item)),
  };
}

export function useDepartments(params?: DepartmentListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: departmentKeys.list(hospitalId, params),
    queryFn: () => departmentsApi.list(params),
  });
}

export function useDepartment(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: departmentKeys.detail(hospitalId, id),
    queryFn: () => departmentsApi.get(id),
    enabled: Boolean(id),
  });
}

export function useCreateDepartment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: DepartmentCreatePayload) => departmentsApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: departmentKeys.all(hospitalId) });
    },
  });
}

export function useUpdateDepartment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: DepartmentUpdatePayload }) =>
      departmentsApi.update(id, payload),
    onMutate: async ({ id, payload }) => {
      await queryClient.cancelQueries({ queryKey: departmentKeys.all(hospitalId) });
      const previous = queryClient.getQueriesData<Paginated<Department>>({
        queryKey: departmentKeys.lists(hospitalId),
      });
      queryClient.setQueriesData<Paginated<Department>>(
        { queryKey: departmentKeys.lists(hospitalId) },
        (page) => {
          if (!page) return page;
          return {
            ...page,
            data: page.data.map((item) =>
              item.id === id
                ? {
                    ...item,
                    name: payload.name ?? item.name,
                    code: payload.code ?? item.code,
                    description:
                      "description" in payload
                        ? payload.description ?? undefined
                        : item.description,
                    isActive: payload.is_active ?? item.isActive,
                    status:
                      payload.is_active == null
                        ? item.status
                        : payload.is_active
                          ? "active"
                          : "paused",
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
    onSuccess: (department) => {
      queryClient.setQueriesData<Paginated<Department>>(
        { queryKey: departmentKeys.lists(hospitalId) },
        (page) => updateDepartmentInPage(page, department),
      );
      queryClient.setQueryData(departmentKeys.detail(hospitalId, department.id), department);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: departmentKeys.all(hospitalId) });
    },
  });
}

export function useDeleteDepartment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => departmentsApi.remove(id),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: departmentKeys.all(hospitalId) });
      const previous = queryClient.getQueriesData<Paginated<Department>>({
        queryKey: departmentKeys.lists(hospitalId),
      });
      queryClient.setQueriesData<Paginated<Department>>(
        { queryKey: departmentKeys.lists(hospitalId) },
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
      queryClient.invalidateQueries({ queryKey: departmentKeys.all(hospitalId) });
    },
  });
}
