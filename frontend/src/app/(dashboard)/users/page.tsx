"use client";

import { ShieldCheck, UserPlus, Users as UsersIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { type Column, DataTable } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { RoleBadge } from "@/components/users/role-badge";
import { UserStatusBadge } from "@/components/users/user-status-badge";
import {
  DepartmentChip,
  LanguageChip,
  RiskBadge,
} from "@/components/users/workforce-badges";
import { routes } from "@/config/routes";
import { LOCALE_LABELS, LOCALES, type TranslationKey, useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { ROLE_PROFILES } from "@/lib/auth/role-profiles";
import { ALL_ROLES, ROLE_LABELS } from "@/lib/constants/roles";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { useUsers } from "@/lib/hooks/use-users";
import { formatRelative, initials } from "@/lib/utils/format";
import { type User } from "@/types/user";

const PAGE_SIZE = 25;
const USER_FETCH_SIZE = 500;

export default function UsersPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    role: "all",
    department: "all",
    status: "all",
    language: "all",
  });
  const debouncedSearch = useDebounce(filters.q, 200);
  const [page, setPage] = React.useState(1);
  const usersQuery = useUsers({ page: 1, pageSize: USER_FETCH_SIZE });
  const users = React.useMemo(() => usersQuery.data?.data ?? [], [usersQuery.data?.data]);

  useKeyboardShortcut("/", (event) => {
    event.preventDefault();
    document.querySelector<HTMLInputElement>('input[aria-label^="Search"]')?.focus();
  });

  const departmentOptions = React.useMemo(() => {
    const set = new Set<string>();
    for (const user of users) {
      if (user.department) set.add(user.department);
    }
    return Array.from(set)
      .sort()
      .map((value) => ({ value, label: value }));
  }, [users]);

  const filtered = React.useMemo(() => {
    const q = debouncedSearch.trim().toLowerCase();
    return users.filter((user) => {
      if (q) {
        const hay = `${user.name} ${user.email} ${ROLE_LABELS[user.role]} ${user.department ?? ""} ${user.title ?? ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (filters.role !== "all" && user.role !== filters.role) return false;
      if (filters.department !== "all" && user.department !== filters.department) return false;
      if (filters.status !== "all" && user.status !== filters.status) return false;
      if (filters.language !== "all" && user.languagePreference !== filters.language) return false;
      return true;
    });
  }, [debouncedSearch, filters, users]);

  const paged = React.useMemo(() => {
    const start = (page - 1) * PAGE_SIZE;
    return filtered.slice(start, start + PAGE_SIZE);
  }, [filtered, page]);

  React.useEffect(() => {
    setPage(1);
  }, [debouncedSearch, filters.role, filters.department, filters.status, filters.language]);

  const columns = React.useMemo<Column<User>[]>(
    () => [
      {
        key: "name",
        header: t("workforce.name"),
        cell: (user) => (
          <Link
            href={routes.users.detail(user.id)}
            className="flex items-center gap-3 hover:underline"
          >
            <Avatar className="h-8 w-8">
              <AvatarFallback className="bg-primary/15 text-xs text-primary">
                {initials(user.name)}
              </AvatarFallback>
            </Avatar>
            <div className="flex min-w-0 flex-col leading-tight">
              <span className="truncate font-medium">{user.name}</span>
              <span className="truncate text-[11px] text-muted-foreground">{user.email}</span>
            </div>
          </Link>
        ),
      },
      {
        key: "role",
        header: t("workforce.filterRole"),
        cell: (user) => (
          <div className="flex flex-wrap items-center gap-1.5">
            <RoleBadge role={user.role} />
            <RiskBadge role={user.role} />
          </div>
        ),
      },
      {
        key: "department",
        header: t("workforce.departmentAssignment"),
        cell: (user) => (
          <div className="flex flex-col gap-0.5 leading-tight">
            <DepartmentChip department={user.department} />
            {user.title ? (
              <span className="text-[11px] text-muted-foreground">{user.title}</span>
            ) : null}
          </div>
        ),
      },
      {
        key: "scope",
        header: t("workforce.scope"),
        responsive: "md",
        cell: (user) => {
          const profile = ROLE_PROFILES[user.role];
          if (!profile) return <span className="text-xs text-muted-foreground">—</span>;
          const primary = profile.primaryModules.slice(0, 4);
          return (
            <div className="flex flex-wrap items-center gap-1">
              {primary.map((moduleId) => (
                <span
                  key={moduleId}
                  className="inline-flex items-center rounded-md border border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-muted-foreground"
                >
                  {moduleId}
                </span>
              ))}
              {profile.primaryModules.length > primary.length ? (
                <span className="text-[10px] text-muted-foreground">
                  +{profile.primaryModules.length - primary.length}
                </span>
              ) : null}
            </div>
          );
        },
      },
      {
        key: "status",
        header: t("workforce.filterStatus"),
        cell: (user) => <UserStatusBadge status={user.status} />,
      },
      {
        key: "language",
        header: t("workforce.filterLanguage"),
        responsive: "lg",
        cell: (user) => <LanguageChip locale={user.languagePreference} />,
      },
      {
        key: "mfa",
        header: t("workforce.mfa"),
        responsive: "lg",
        cell: (user) =>
          user.mfaEnabled ? (
            <span className="inline-flex items-center gap-1 text-xs text-success">
              <ShieldCheck className="h-3 w-3" />
              {t("common.on")}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs text-warning">
              {t("common.off")}
            </span>
          ),
      },
      {
        key: "lastLogin",
        header: t("workforce.lastLogin"),
        responsive: "lg",
        cell: (user) => (
          <span className="text-xs text-muted-foreground">
            {user.lastLoginAt ? formatRelative(user.lastLoginAt) : "—"}
          </span>
        ),
      },
    ],
    [t],
  );

  const chips = [
    filters.q
      ? {
          id: "q",
          label: t("search.aria"),
          value: `"${filters.q}"`,
          onClear: () => setFilters({ q: "" }),
        }
      : null,
    filters.role !== "all"
      ? {
          id: "role",
          label: t("workforce.filterRole"),
          value: t(`role.${filters.role}` as TranslationKey),
          onClear: () => setFilters({ role: "all" }),
        }
      : null,
    filters.department !== "all"
      ? {
          id: "department",
          label: t("workforce.filterDepartment"),
          value: filters.department,
          onClear: () => setFilters({ department: "all" }),
        }
      : null,
    filters.status !== "all"
      ? {
          id: "status",
          label: t("workforce.filterStatus"),
          value:
            filters.status === "active"
              ? t("common.active")
              : filters.status === "invited"
                ? t("common.invited")
                : filters.status === "suspended"
                  ? t("common.suspended")
                  : filters.status === "disabled"
                    ? t("common.disabled")
                    : filters.status,
          onClear: () => setFilters({ status: "all" }),
        }
      : null,
    filters.language !== "all"
      ? {
          id: "language",
          label: t("workforce.filterLanguage"),
          value: LOCALE_LABELS[filters.language as keyof typeof LOCALE_LABELS] ?? filters.language,
          onClear: () => setFilters({ language: "all" }),
        }
      : null,
  ];

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("workforce.title") }]} />
      <PageHeader
        title={t("workforce.title")}
        description={t("workforce.description")}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link href={routes.admin.roles}>
                <ShieldCheck className="h-4 w-4" /> {t("workforce.manageRoles")}
              </Link>
            </Button>
            <Button disabled title={t("workforce.inviteDisabled")}>
              <UserPlus className="h-4 w-4" /> {t("workforce.invite")}
            </Button>
          </>
        }
      />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder={`${t("workforce.searchPlaceholder")}  ( / )`}
        values={{
          role: filters.role,
          department: filters.department,
          status: filters.status,
          language: filters.language,
        }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          {
            id: "role",
            label: t("workforce.filterRole"),
            width: "w-[180px]",
            options: ALL_ROLES.map((role) => ({ value: role, label: t(`role.${role}` as TranslationKey) })),
          },
          {
            id: "department",
            label: t("workforce.filterDepartment"),
            width: "w-[180px]",
            options: departmentOptions,
          },
          {
            id: "status",
            label: t("workforce.filterStatus"),
            width: "w-[160px]",
            options: [
              { value: "active", label: t("common.active") },
              { value: "invited", label: t("common.invited") },
              { value: "suspended", label: t("common.suspended") },
              { value: "disabled", label: t("common.disabled") },
            ],
          },
          {
            id: "language",
            label: t("workforce.filterLanguage"),
            width: "w-[160px]",
            options: LOCALES.map((locale) => ({ value: locale, label: LOCALE_LABELS[locale] })),
          },
        ]}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />

      <DataTable
        columns={columns}
        rows={paged}
        rowKey={(user) => user.id}
        density="compact"
        stickyHeader
        isLoading={usersQuery.isLoading}
        error={
          usersQuery.isError
            ? { message: getApiErrorMessage(usersQuery.error), onRetry: () => usersQuery.refetch() }
            : null
        }
        page={page}
        pageSize={PAGE_SIZE}
        total={filtered.length}
        onPageChange={setPage}
        onRowClick={(user) => router.push(routes.users.detail(user.id))}
        emptyTitle={t("pages.users.noUsers")}
        emptyDescription={t("pages.users.noUsersDesc")}
        emptyAction={
          chips.some(Boolean) ? (
            <Button variant="outline" size="sm" onClick={() => resetFilters()}>
              {t("common.resetFilters")}
            </Button>
          ) : (
            <Button size="sm" disabled title={t("workforce.inviteDisabled")}>
              <UsersIcon className="h-4 w-4" /> {t("workforce.invite")}
            </Button>
          )
        }
        footerLeft={
          <span className="inline-flex items-center gap-2">
            <span>
              {filtered.length} / {users.length}
            </span>
            <span className="text-[11px] text-muted-foreground">
              {t("workforce.auditHint")}
            </span>
          </span>
        }
      />
    </>
  );
}
