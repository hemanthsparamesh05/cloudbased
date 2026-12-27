import Link from "next/link";
import { Card } from "@/components/ui/card";

export default function ForgotPasswordPage() {
  return (
    <div className="flex min-h-[100dvh] items-center justify-center px-4">
      <Card className="w-full max-w-md space-y-2 p-6 text-center">
        <h1 className="text-xl font-semibold text-[var(--hb-ink)]">Password reset isn&apos;t available</h1>
        <p className="text-sm text-[var(--hb-ink-muted)]">This prototype uses fixed demo accounts.</p>
        <Link href="/login" className="inline-block text-sm font-semibold text-sky-700 hover:underline dark:text-sky-300">
          Back to sign in
        </Link>
      </Card>
    </div>
  );
}
