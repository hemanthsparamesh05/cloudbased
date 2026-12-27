import Link from "next/link";
import { Card } from "@/components/ui/card";

export default function ReportsPage() {
  return (
    <Card className="mx-auto max-w-xl space-y-2 p-8 text-center">
      <h1 className="text-xl font-semibold text-[var(--hb-ink)]">Reports aren&apos;t built yet</h1>
      <p className="text-sm text-[var(--hb-ink-muted)]">PDF and scheduled reports are planned. You can export the claims list as CSV today.</p>
      <Link href="/claims" className="inline-block text-sm font-semibold text-sky-700 hover:underline dark:text-sky-300">
        Go to claims
      </Link>
    </Card>
  );
}
