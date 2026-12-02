"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useAuditLogs } from "@/lib/hooks/use-audit";
import { formatDateTime } from "@/lib/utils/format";
import { type AuditSeverity } from "@/types/audit";

const SEVERITY_VARIANT: Record<AuditSeverity, React.ComponentProps<typeof Badge>["variant"]> = {
  info: "muted",
  notice: "default",
  warning: "warning",
  critical: "destructive",
};

const SEVERITY_LABEL_KEY: Record<AuditSeverity, TranslationKey> = {
  info: "pages.auditLogs.severity.info",
  notice: "pages.auditLogs.severity.notice",
  warning: "pages.auditLogs.severity.warning",
  critical: "pages.auditLogs.severity.critical",
};

export default function AuditLogsPage() {
  const { t } = useI18n();
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<string>("all");
  const [severity, setSeverity] = useState<string>("all");
  const logsQuery = useAuditLogs({ page: 1, pageSize: 200 });
  const logs = useMemo(() => logsQuery.data?.data ?? [], [logsQuery.data?.data]);
  const categories = useMemo(
    () => Array.from(new Set(logs.map((log) => log.category))).sort(),
    [logs],
  );

  const filtered = logs.filter((l) => {
    const text = `${l.actor} ${l.action} ${l.resource}`.toLowerCase();
    const matches = !search || text.includes(search.toLowerCase());
    const catOk = category === "all" || l.category === category;
    const sevOk = severity === "all" || l.severity === severity;
    return matches && catOk && sevOk;
  });

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.auditLogs.title") }]} />
      <PageHeader
        title={t("pages.auditLogs.title")}
        description={t("pages.auditLogs.description")}
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("pages.auditLogs.search")}
            className="pl-9"
          />
        </div>
        <Select value={category} onValueChange={setCategory}>
          <SelectTrigger className="w-full sm:w-44">
            <SelectValue placeholder={t("pages.auditLogs.category")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("pages.auditLogs.allCategories")}</SelectItem>
            {categories.map((item) => (
              <SelectItem key={item} value={item}>
                {item}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={severity} onValueChange={setSeverity}>
          <SelectTrigger className="w-full sm:w-40">
            <SelectValue placeholder={t("pages.auditLogs.severity")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("pages.auditLogs.allSeverities")}</SelectItem>
            <SelectItem value="info">{t("pages.auditLogs.severity.info")}</SelectItem>
            <SelectItem value="notice">{t("pages.auditLogs.severity.notice")}</SelectItem>
            <SelectItem value="warning">{t("pages.auditLogs.severity.warning")}</SelectItem>
            <SelectItem value="critical">{t("pages.auditLogs.severity.critical")}</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {logsQuery.isError ? (
        <ErrorState
          description={getApiErrorMessage(logsQuery.error)}
          onRetry={() => logsQuery.refetch()}
        />
      ) : null}

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>{t("pages.auditLogs.when")}</TableHead>
                <TableHead>{t("pages.auditLogs.actor")}</TableHead>
                <TableHead>{t("pages.auditLogs.action")}</TableHead>
                <TableHead>{t("pages.auditLogs.resource")}</TableHead>
                <TableHead>{t("pages.auditLogs.ip")}</TableHead>
                <TableHead>{t("pages.auditLogs.severity")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {logsQuery.isLoading ? (
                Array.from({ length: 8 }).map((_, index) => (
                  <TableRow key={`audit-skeleton-${index}`} className="hover:bg-transparent">
                    {Array.from({ length: 6 }).map((__, cell) => (
                      <TableCell key={cell}>
                        <div className="h-4 w-24 animate-pulse rounded bg-muted/40" />
                      </TableCell>
                    ))}
                  </TableRow>
                ))
              ) : filtered.length ? (
                filtered.map((l) => (
                  <TableRow key={l.id}>
                    <TableCell className="font-mono text-xs text-muted-foreground">
                      {formatDateTime(l.at)}
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-col">
                        <span className="font-medium">{l.actor}</span>
                        <span className="text-xs text-muted-foreground">{l.actorRole}</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-col">
                        <span className="font-mono text-xs">{l.action}</span>
                        <span className="text-[10px] uppercase tracking-wider text-muted-foreground">
                          {l.category}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="font-mono text-xs">{l.resource}</TableCell>
                    <TableCell className="font-mono text-xs text-muted-foreground">
                      {l.ip ?? "—"}
                    </TableCell>
                    <TableCell>
                      <Badge variant={SEVERITY_VARIANT[l.severity]}>{t(SEVERITY_LABEL_KEY[l.severity])}</Badge>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={6} className="py-12 text-center text-sm text-muted-foreground">
                    {t("pages.auditLogs.empty")}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </>
  );
}
