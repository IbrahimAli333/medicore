"use client";

import { BedDouble, MapPin, Users } from "lucide-react";
import { useParams } from "next/navigation";

import { DepartmentStatusBadge } from "@/components/departments/department-status-badge";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useDepartment } from "@/lib/hooks/use-departments";
import { useStaff } from "@/lib/hooks/use-staff";
import { initials } from "@/lib/utils/format";

export default function DepartmentDetailPage() {
  const params = useParams<{ id: string }>();
  const departmentId = params.id;
  const departmentQuery = useDepartment(departmentId);
  const staffQuery = useStaff({ page: 1, pageSize: 100, departmentId });

  if (departmentQuery.isLoading) {
    return <EmptyState title="Loading department" description="Fetching live department data." />;
  }

  if (departmentQuery.isError || !departmentQuery.data) {
    return (
      <EmptyState
        title="Department unavailable"
        description={getApiErrorMessage(departmentQuery.error)}
        action={
          <Button variant="outline" onClick={() => departmentQuery.refetch()}>
            Retry
          </Button>
        }
      />
    );
  }

  const dept = departmentQuery.data;
  const staff = staffQuery.isError ? [] : staffQuery.data?.data ?? [];
  const staffCount = staffQuery.isError || staffQuery.isLoading ? "—" : String(staff.length);

  return (
    <>
      <Breadcrumbs
        items={[
          { label: "Home", href: routes.dashboard },
          { label: "Departments", href: routes.departments.list },
          { label: dept.name },
        ]}
      />
      <PageHeader
        title={dept.name}
        description={`${dept.code} · Location not set`}
        actions={<DepartmentStatusBadge status={dept.status} />}
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Card>
          <CardContent className="flex items-center gap-3 p-5">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary/10 text-primary">
              <Users className="h-4 w-4" />
            </span>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Staff
              </p>
              <p className="text-xl font-semibold tabular-nums">{staffCount}</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-3 p-5">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary/10 text-primary">
              <BedDouble className="h-4 w-4" />
            </span>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Bed occupancy
              </p>
              <p className="text-xl font-semibold tabular-nums">—</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-3 p-5">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary/10 text-primary">
              <MapPin className="h-4 w-4" />
            </span>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Location
              </p>
              <p className="text-sm font-medium">—</p>
            </div>
          </CardContent>
        </Card>
      </section>

      <Tabs defaultValue="staff">
        <TabsList>
          <TabsTrigger value="staff">Staff ({staffCount})</TabsTrigger>
          <TabsTrigger value="visits">Active visits</TabsTrigger>
          <TabsTrigger value="overview">Overview</TabsTrigger>
        </TabsList>

        <TabsContent value="staff">
          <Card>
            <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3">
              {staffQuery.isError ? (
                <ErrorState
                  title="Staff roster unavailable"
                  description={getApiErrorMessage(staffQuery.error)}
                  onRetry={() => staffQuery.refetch()}
                  className="col-span-full"
                />
              ) : null}
              {!staffQuery.isError
                ? staff.map((member) => (
                    <div
                      key={member.id}
                      className="flex items-center gap-3 rounded-md border border-border bg-surface-elevated p-3"
                    >
                      <Avatar className="h-9 w-9">
                        <AvatarFallback className="bg-primary/15 text-primary text-xs">
                          {initials(`${member.firstName} ${member.lastName}`)}
                        </AvatarFallback>
                      </Avatar>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">
                          {member.firstName} {member.lastName}
                        </p>
                        <p className="truncate text-xs text-muted-foreground">
                          {member.title ?? member.role}
                        </p>
                      </div>
                    </div>
                  ))
                : null}
              {!staffQuery.isError && !staffQuery.isLoading && staff.length === 0 ? (
                <p className="col-span-full py-6 text-center text-sm text-muted-foreground">
                  No staff rostered to this department yet.
                </p>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="visits">
          <EmptyState
            title="Visits are not connected in this pass"
            description="Department and staff data are live. Visit integration remains isolated for the next module."
          />
        </TabsContent>

        <TabsContent value="overview">
          <Card>
            <CardHeader>
              <CardTitle>About</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              {dept.description ?? "No description yet."}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </>
  );
}
