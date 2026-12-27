"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { fetchPolicyHolders, type PolicyHolder } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";

function state(h: PolicyHolder): string {
  // YYYY-MM-DD in local time, so dates compare as text.
  const today = new Date().toLocaleDateString("en-CA");
  if (h.status !== "active") return h.status;
  return h.validityEnd < today ? "expired" : "active";
}

export default function PolicyHoldersPage() {
  const q = useQuery({ queryKey: ["policy-holders"], queryFn: fetchPolicyHolders });
  const [search, setSearch] = useState("");
  const s = search.trim().toLowerCase();
  const rows = (q.data ?? []).filter((h) =>
    [h.policyId, h.memberName, h.patientId].some((v) => v.toLowerCase().includes(s)),
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--hb-ink)]">
            Policy holders
          </h1>
          <p className="text-sm text-[var(--hb-ink-muted)]">
            {q.data ? `${rows.length} of ${q.data.length} policies` : "Policies on record"}
          </p>
        </div>
        <Input
          className="max-w-sm"
          placeholder="Search name, policy or patient ID…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search policy holders"
        />
      </div>
      {q.isError ? (
        <Card className="p-6 text-sm text-[var(--hb-ink-muted)]">{q.error.message}</Card>
      ) : q.isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[860px] text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500 dark:bg-slate-900/50 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3">Policy</th>
                  <th className="px-4 py-3">Member</th>
                  <th className="px-4 py-3">Coverage</th>
                  <th className="px-4 py-3">Sum insured</th>
                  <th className="px-4 py-3">Valid until</th>
                  <th className="px-4 py-3">Claims</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {rows.map((h) => (
                  <tr key={h.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-sky-700 dark:text-sky-300">
                      {h.policyId}
                    </td>
                    <td className="px-4 py-3">
                      {h.memberName}
                      <span className="block font-mono text-[11px] text-[var(--hb-ink-muted)]">
                        {h.patientId}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[var(--hb-ink-muted)]">{h.coverageType}</td>
                    <td className="px-4 py-3">{formatCurrency(h.sumInsured)}</td>
                    <td className="px-4 py-3">{formatDate(h.validityEnd)}</td>
                    <td className="px-4 py-3">{h.claimCount}</td>
                    <td className="px-4 py-3">
                      <Badge tone={state(h) === "active" ? "success" : "warning"} className="capitalize">
                        {state(h)}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {rows.length === 0 ? (
              <p className="px-4 py-6 text-center text-sm text-[var(--hb-ink-muted)]">No matching policies.</p>
            ) : null}
          </div>
        </Card>
      )}
    </div>
  );
}
