import { Badge } from "@/components/ui/badge";
import { type UserStatus } from "@/types/user";

const VARIANT: Record<UserStatus, React.ComponentProps<typeof Badge>["variant"]> = {
  active: "success",
  invited: "warning",
  suspended: "destructive",
  disabled: "muted",
};

const LABEL: Record<UserStatus, string> = {
  active: "Active",
  invited: "Invited",
  suspended: "Suspended",
  disabled: "Disabled",
};

export function UserStatusBadge({ status }: { status: UserStatus }) {
  return <Badge variant={VARIANT[status]}>{LABEL[status]}</Badge>;
}
