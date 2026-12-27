import Link from "next/link";
import { Card } from "@/components/ui/card";

export default function CommunicationsPage() {
  return (
    <Card className="mx-auto max-w-xl space-y-2 p-8 text-center">
      <h1 className="text-xl font-semibold text-[var(--hb-ink)]">Messaging isn&apos;t built yet</h1>
      <p className="text-sm text-[var(--hb-ink-muted)]">Hospitals and reviewers currently communicate through claim status, notifications and documents.</p>
      <Link href="/notifications" className="inline-block text-sm font-semibold text-sky-700 hover:underline dark:text-sky-300">
        Go to notifications
      </Link>
    </Card>
  );
}
