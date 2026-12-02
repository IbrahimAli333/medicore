import { ReceptionWorkspace } from "@/components/reception/reception-workspace";

// No per-page <title>: metadata is rendered on the server, which does not know
// the user's UI language, so the tab keeps the language-neutral product name.
export default function ReceptionPage() {
  return <ReceptionWorkspace />;
}
