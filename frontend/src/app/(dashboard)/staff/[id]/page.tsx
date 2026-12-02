"use client";

import { Calendar, Mail, Phone, Stethoscope } from "lucide-react";
import { useParams } from "next/navigation";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { EmptyState } from "@/components/shared/empty-state";
import { PageHeader } from "@/components/shared/page-header";
import { ShiftStatusBadge } from "@/components/staff/shift-status-badge";
import { StaffStatusBadge } from "@/components/staff/staff-status-badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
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
import { RoleBadge } from "@/components/users/role-badge";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { ROLE_LABELS } from "@/lib/constants/roles";
import { useStaffMember } from "@/lib/hooks/use-staff";
import { formatDate, formatPhone, initials } from "@/lib/utils/format";

export default function StaffDetailPage() {
  const params = useParams<{ id: string }>();
  const staffQuery = useStaffMember(params.id);

  if (staffQuery.isLoading) {
    return <EmptyState title="Loading staff profile" description="Fetching live staff data." />;
  }

  if (staffQuery.isError || !staffQuery.data) {
    return (
      <EmptyState
        title="Staff profile unavailable"
        description={getApiErrorMessage(staffQuery.error)}
        action={
          <Button variant="outline" onClick={() => staffQuery.refetch()}>
            Retry
          </Button>
        }
      />
    );
  }

  const member = staffQuery.data;

  return (
    <>
      <Breadcrumbs
        items={[
          { label: "Home", href: routes.dashboard },
          { label: "Staff", href: routes.staff.list },
          { label: `${member.firstName} ${member.lastName}` },
        ]}
      />
      <PageHeader
        title={`${member.firstName} ${member.lastName}`}
        description={`${member.title ?? ROLE_LABELS[member.role]} · ${member.departmentName ?? "Unassigned"}`}
        actions={
          <Button variant="outline" asChild>
            <a href={`mailto:${member.email}`}>
              <Mail className="h-4 w-4" /> Email
            </a>
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardContent className="flex flex-col items-center gap-3 p-6 text-center">
            <Avatar className="h-20 w-20">
              <AvatarFallback className="bg-primary/15 text-primary text-xl">
                {initials(`${member.firstName} ${member.lastName}`)}
              </AvatarFallback>
            </Avatar>
            <div>
              <p className="text-base font-semibold">
                {member.firstName} {member.lastName}
              </p>
              <p className="text-xs text-muted-foreground">{member.email}</p>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-1.5">
              <RoleBadge role={member.role} />
              <StaffStatusBadge status={member.status} />
              <ShiftStatusBadge status={member.shiftStatus} />
            </div>
            <div className="mt-3 w-full space-y-2 text-left text-sm">
              <Row label="Title" value={member.title ?? "—"} />
              <Row label="Department" value={member.departmentName ?? "—"} />
              <Row label="Employment" value="Full-time" />
              <Row label="Hire date" value={formatDate(member.hireDate)} />
              <Row label="Employee ID" value={member.employeeId ?? "—"} mono />
            </div>
            {member.specialties && member.specialties.length > 0 ? (
              <div className="flex flex-wrap items-center justify-center gap-1.5">
                {member.specialties.map((specialty) => (
                  <Badge key={specialty} variant="muted">
                    {specialty}
                  </Badge>
                ))}
              </div>
            ) : null}
          </CardContent>
        </Card>

        <div className="lg:col-span-2">
          <Tabs defaultValue="schedule">
            <TabsList>
              <TabsTrigger value="schedule">Schedule</TabsTrigger>
              <TabsTrigger value="visits">Active visits</TabsTrigger>
              <TabsTrigger value="contact">Contact & departments</TabsTrigger>
            </TabsList>

            <TabsContent value="schedule">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
                  <CardTitle>Upcoming appointments</CardTitle>
                  <Calendar className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <EmptyState
                    title="Appointments are not connected in this pass"
                    description="Staff profile data is live. Scheduling integration remains isolated for the appointments module."
                    className="border-0"
                  />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="visits">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
                  <CardTitle>Visits in progress</CardTitle>
                  <Stethoscope className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <EmptyState
                    title="Visits are not connected in this pass"
                    description="Staff profile data is live. Encounter integration remains isolated for the visits module."
                    className="border-0"
                  />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="contact">
              <Card>
                <CardContent className="grid grid-cols-1 gap-4 p-6 sm:grid-cols-2">
                  <Detail icon={<Mail className="h-4 w-4" />} label="Email" value={member.email} />
                  <Detail icon={<Phone className="h-4 w-4" />} label="Phone" value={formatPhone(member.phone)} />
                  <Detail label="Primary dept" value={member.departmentName ?? "—"} />
                  <Detail label="Secondary depts" value="—" />
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </>
  );
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-2 border-b border-border/50 py-1.5 last:border-b-0">
      <span className="text-xs uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span className={mono ? "font-mono text-xs" : "text-right text-sm"}>
        {value}
      </span>
    </div>
  );
}

function Detail({
  icon,
  label,
  value,
}: {
  icon?: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="flex items-start gap-2">
      {icon ? (
        <span className="mt-0.5 flex h-7 w-7 items-center justify-center rounded-md bg-muted text-muted-foreground">
          {icon}
        </span>
      ) : null}
      <div className="min-w-0">
        <p className="text-xs uppercase tracking-wider text-muted-foreground">
          {label}
        </p>
        <p className="truncate text-sm">{value}</p>
      </div>
    </div>
  );
}
