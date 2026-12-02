"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useI18n } from "@/i18n";
import { useInsuranceProviders } from "@/lib/hooks/use-insurance";

const SELF_PAY = "__self_pay__";

interface InsuranceProviderSelectProps {
  id?: string;
  value?: string;
  /** Called with the payer's id and name, or undefined for self-pay. */
  onChange: (provider: { id: string; name: string } | undefined) => void;
}

/** Picks a payer from the hospital's insurer list so patients link to a real record. */
export function InsuranceProviderSelect({ id, value, onChange }: InsuranceProviderSelectProps) {
  const { t } = useI18n();
  const { data, isLoading } = useInsuranceProviders({ page: 1, pageSize: 200, isActive: true });
  const providers = data?.data ?? [];

  return (
    <Select
      value={value || SELF_PAY}
      onValueChange={(next) => {
        const provider = providers.find((item) => item.id === next);
        onChange(provider ? { id: provider.id, name: provider.name } : undefined);
      }}
      disabled={isLoading}
    >
      <SelectTrigger id={id}>
        <SelectValue placeholder={t("patientForm.providerPlaceholder")} />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={SELF_PAY}>{t("patientRegistration.selfPay")}</SelectItem>
        {providers.map((provider) => (
          <SelectItem key={provider.id} value={provider.id}>
            {provider.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
