import Link from "next/link";

import {
  notificationEntityHref,
  withoutRawEntityId,
} from "@/components/notifications/notification-utils";

interface NotificationEntityTextProps {
  text: string;
  sourceEntityType?: string;
  sourceEntityId?: string;
}

export function NotificationEntityText({
  text,
  sourceEntityType,
  sourceEntityId,
}: NotificationEntityTextProps) {
  const visibleText = withoutRawEntityId(text, sourceEntityType);
  const href = notificationEntityHref(sourceEntityType, sourceEntityId);
  return href ? <Link href={href}>{visibleText}</Link> : <>{visibleText}</>;
}
