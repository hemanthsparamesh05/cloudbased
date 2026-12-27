"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { fetchDashboardCharts, fetchFraudInsights } from "@/lib/api";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { FraudHeatmap } from "@/components/dashboard/fraud-heatmap";
import { ClaimClusterChart } from "@/components/charts/claim-cluster-chart";

export default function FraudPage() {
  const q = useQuery({ queryKey: ["fraud"], queryFn: fetchFraudInsights });
  const c = useQuery({ queryKey: ["dash-charts"], queryFn: fetchDashboardCharts });
  const summary = [
    { label: "Average risk score", value: q.data ? `${q.data.averageRisk}%` : "—" },
    { label: "High-risk claims", value: q.data?.highRiskCount ?? "—" },
    { label: "Claims scored", value: q.data?.claimCount ?? "—" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--hb-ink)]">
          Fraud detection
        </h1>
        <p className="max-w-2xl text-sm text-[var(--hb-ink-muted)]">
          Model risk scores and duplicate checks across all claims. A high score means review, not proof.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {summary.map((item) => (
          <Card key={item.label} className="p-5">
            <p className="text-xs font-medium text-[var(--hb-ink-muted)]">{item.label}</p>
            <p className="mt-1 text-3xl font-semibold tracking-tight text-[var(--hb-ink)]">{item.value}</p>
          </Card>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {[
          { title: "Hospitals by average risk", rows: q.data?.hospitals },
          { title: "Doctors by average risk", rows: q.data?.doctors },
        ].map((list) => (
          <Card key={list.title}>
            <CardHeader>
              <CardTitle>{list.title}</CardTitle>
              <CardDescription>Averages over few claims can mislead</CardDescription>
            </CardHeader>
            <div className="divide-y divide-slate-100 px-5 pb-4 dark:divide-slate-800">
              {q.isLoading
                ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="my-3 h-10" />)
                : (list.rows ?? []).map((r) => (
                    <div key={r.name} className="flex items-center justify-between gap-3 py-3 text-sm">
                      <div>
                        <p className="font-semibold text-[var(--hb-ink)]">{r.name}</p>
                        <p className="text-xs text-[var(--hb-ink-muted)]">
                          {r.claims} claim(s), {r.highRisk} high risk
                        </p>
                      </div>
                      <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold text-[var(--hb-ink)] dark:bg-slate-800">
                        {r.avgRisk}%
                      </span>
                    </div>
                  ))}
            </div>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Possible duplicate claims</CardTitle>
          <CardDescription>The same test used when a claim is submitted or approved</CardDescription>
        </CardHeader>
        <div className="px-5 pb-5 text-sm">
          {q.isLoading ? (
            <Skeleton className="h-16" />
          ) : q.data?.duplicates.length ? (
            <ul className="space-y-3">
              {q.data.duplicates.map((d) => (
                <li key={d.pair} className="rounded-2xl border border-rose-200/60 p-3 dark:border-rose-900/40">
                  <p className="flex flex-wrap gap-3 font-mono text-xs font-semibold">
                    {d.pair.split(" / ").map((id) => (
                      <Link key={id} href={`/claim/${id}`} className="text-sky-700 hover:underline dark:text-sky-300">
                        {id}
                      </Link>
                    ))}
                  </p>
                  <p className="mt-1 text-xs text-[var(--hb-ink-muted)]">{d.reason}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[var(--hb-ink-muted)]">No duplicates found among open and approved claims.</p>
          )}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Risk score vs claim amount</CardTitle>
            <CardDescription>One dot per claim</CardDescription>
          </CardHeader>
          {c.isLoading ? (
            <Skeleton className="mx-4 mb-4 h-[260px]" />
          ) : (
            <ClaimClusterChart data={c.data?.clusters ?? []} />
          )}
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Average risk by hospital</CardTitle>
            <CardDescription>All claims on record</CardDescription>
          </CardHeader>
          <div className="px-2 pb-4">
            {c.isLoading ? <Skeleton className="h-[200px]" /> : <FraudHeatmap cells={c.data?.fraudHeat ?? []} />}
          </div>
        </Card>
      </div>
    </div>
  );
}
