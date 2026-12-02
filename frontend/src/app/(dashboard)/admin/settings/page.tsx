import { type Metadata } from "next";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";

export const metadata: Metadata = {
  title: "System settings",
};

export default function AdminSettingsPage() {
  return (
    <>
      <Breadcrumbs
        items={[
          { label: "Home", href: routes.dashboard },
          { label: "Admin", href: routes.admin.overview },
          { label: "Settings" },
        ]}
      />
      <PageHeader
        title="System settings"
        description="Org-wide configuration. Changes are audited."
      />

      <Tabs defaultValue="organization">
        <TabsList>
          <TabsTrigger value="organization">Organization</TabsTrigger>
          <TabsTrigger value="security">Security</TabsTrigger>
          <TabsTrigger value="integrations">Integrations</TabsTrigger>
          <TabsTrigger value="data">Data & retention</TabsTrigger>
        </TabsList>

        <TabsContent value="organization" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Organization profile</CardTitle>
              <CardDescription>Branding shown to patients in receipts and portals.</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <FormField label="Legal name"><Input defaultValue="MediCore Regional Hospital" /></FormField>
              <FormField label="Short name"><Input defaultValue="MediCore" /></FormField>
              <FormField label="Support email"><Input type="email" defaultValue="support@medicore.health" /></FormField>
              <FormField label="Support phone"><Input defaultValue="+1 (800) 555-0100" /></FormField>
              <div className="md:col-span-2">
                <FormField label="Address">
                  <Textarea defaultValue="100 Wellness Ave, Suite 2200&#10;Boston, MA 02101" />
                </FormField>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="security" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Authentication</CardTitle>
              <CardDescription>Password and session policies for all users.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <SettingRow
                label="Require MFA"
                description="Force all staff to enroll a second factor."
                control={<Button variant="secondary" size="sm">Enabled</Button>}
              />
              <SettingRow
                label="Session timeout"
                description="Automatically sign users out after inactivity."
                control={<Input defaultValue="30 min" className="w-32" />}
              />
              <SettingRow
                label="Password expiry"
                description="Days before users must rotate credentials."
                control={<Input defaultValue="90" className="w-24" />}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="integrations" className="space-y-4">
          <Card>
            <CardContent className="py-12 text-center text-sm text-muted-foreground">
              EHR exchange (FHIR), payment gateways, lab/imaging connectors — connect once your providers are wired.
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="data" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Data retention</CardTitle>
              <CardDescription>How long the system keeps logs and inactive records.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <SettingRow
                label="Audit log retention"
                description="Minimum 6 years for HIPAA compliance."
                control={<Input defaultValue="2555 days" className="w-40" />}
              />
              <SettingRow
                label="Patient soft-delete window"
                description="Time before merged/deleted records are purged."
                control={<Input defaultValue="180 days" className="w-32" />}
              />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </>
  );
}

function SettingRow({
  label,
  description,
  control,
}: {
  label: string;
  description: string;
  control: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 border-b border-border/50 pb-4 last:border-b-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <p className="text-sm font-medium">{label}</p>
        <p className="text-xs text-muted-foreground">{description}</p>
      </div>
      {control}
    </div>
  );
}
