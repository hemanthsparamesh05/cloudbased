"use client";

import { motion } from "framer-motion";
import { Stethoscope } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  fetchClaim,
  fetchClaimReview,
  rescoreClaim,
  updateClaimStatus,
} from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth-store";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { RiskGauge } from "@/components/charts/risk-gauge";
import { ClaimDocuments } from "@/components/claims/claim-documents";
import type { ClaimStatus } from "@/types";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const tabs = ["Overview", "AI analysis", "History"] as const;
type Tab = (typeof tabs)[number];

export function ClaimDetailClient({ claimId }: { claimId: string }) {
  const [tab, setTab] = useState<Tab>("Overview");
  const queryClient = useQueryClient();
  const q = useQuery({ queryKey: ["claim", claimId], queryFn: () => fetchClaim(claimId) });
  // Keys start with ["claim", claimId] so one invalidation refreshes both.
  const review = useQuery({
    queryKey: ["claim", claimId, "review"],
    queryFn: () => fetchClaimReview(claimId),
  });
  const role = useAuthStore((st) => st.user?.role);
  const canDecide = role === "insurance_admin" || role === "claim_reviewer";

  async function setStatus(next: ClaimStatus) {
    try {
      await updateClaimStatus(claimId, next);
      await queryClient.invalidateQueries({ queryKey: ["claim", claimId] });
      await queryClient.invalidateQueries({ queryKey: ["claims"] });
      toast.success(next === "documents_requested" ? "Documents requested" : `Claim ${next}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function runRescore() {
    try {
      await rescoreClaim(claimId);
      await queryClient.invalidateQueries({ queryKey: ["claim", claimId] });
      toast.success("ML rescore complete");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Rescore failed");
    }
  }

  if (q.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-[420px]" />
      </div>
    );
  }

  if (!q.data) {
    return (
      <Card className="p-8 text-center">
        <p className="text-sm text-[var(--hb-ink-muted)]">Claim not found.</p>
        <Link
          href="/claims"
          className="mt-4 inline-flex rounded-xl border border-slate-200/80 bg-white px-4 py-2 text-sm font-medium text-slate-800 shadow-sm hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100 dark:hover:bg-slate-900"
        >
          Back to claims
        </Link>
      </Card>
    );
  }

  const c = q.data;
  const r = review.data;
  const closed = c.status === "approved" || c.status === "rejected";
  const outdated = r !== undefined && Math.abs(r.currentScore - c.riskScore) > 0.1;
  const prices = r?.comparison
    ? [
        { name: "This bill", amount: c.amount },
        { name: "Typical for treatment", amount: r.comparison.typicalAmount },
      ]
    : null;
  const nextStep =
    c.riskLevel === "high"
      ? "Hold for detailed review and ask the hospital for an itemised bill."
      : c.riskLevel === "medium"
        ? "Check the reasons above before approving."
        : "No strong warning signs from the model. Complete the normal review.";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-sky-700 dark:text-sky-300">
            Claim workspace
          </p>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--hb-ink)]">
            {c.id}
          </h1>
          <p className="text-sm text-[var(--hb-ink-muted)]">
            {c.patientName} · {c.hospital}
          </p>
        </div>
        {canDecide ? (
          <div className="flex flex-wrap gap-2">
            {closed ? null : (
              <>
                <Button className="rounded-xl" type="button" onClick={() => void setStatus("approved")}>
                  Approve
                </Button>
                <Button variant="danger" className="rounded-xl" type="button" onClick={() => void setStatus("rejected")}>
                  Reject
                </Button>
                <Button variant="secondary" className="rounded-xl" type="button" onClick={() => void setStatus("flagged")}>
                  Flag
                </Button>
                <Button
                  variant="secondary"
                  className="rounded-xl"
                  type="button"
                  onClick={() => void setStatus("documents_requested")}
                >
                  Request documents
                </Button>
              </>
            )}
            <Button variant="secondary" className="rounded-xl" type="button" onClick={() => void runRescore()}>
              Rescore (ML)
            </Button>
          </div>
        ) : null}
        <Badge tone="info" className="self-start capitalize lg:self-center">
          {c.status.replace("_", " ")}
        </Badge>
      </div>

      <div className="flex flex-wrap gap-2 rounded-2xl border border-slate-200/70 bg-white/70 p-1 dark:border-slate-800 dark:bg-slate-950/50">
        {tabs.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`relative rounded-xl px-4 py-2 text-sm font-medium transition ${
              tab === t
                ? "text-[var(--hb-ink)]"
                : "text-[var(--hb-ink-muted)] hover:text-[var(--hb-ink)]"
            }`}
          >
            {tab === t ? (
              <motion.span
                layoutId="claimTab"
                className="absolute inset-0 rounded-xl bg-slate-100 shadow-sm dark:bg-slate-900"
              />
            ) : null}
            <span className="relative z-10">{t}</span>
          </button>
        ))}
      </div>

      {tab === "Overview" ? (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Patient & policy</CardTitle>
              <CardDescription>Structured intake for clinical and financial reviewers</CardDescription>
            </CardHeader>
            <dl className="grid gap-3 px-5 pb-5 sm:grid-cols-2">
              <Field label="Patient" value={c.patientName} />
              <Field label="Patient ID" value={c.patientId} mono />
              <Field label="Policy" value={c.policyId} mono />
              <Field label="Coverage" value={c.coverageType} />
              <Field label="Validity" value={`Through ${formatDate(c.validityEnd)}`} />
              <Field label="Hospital" value={c.hospital} />
              <Field label="Admission" value={formatDate(c.admissionDate)} />
              <Field label="Discharge" value={formatDate(c.dischargeDate)} />
              <Field label="Diagnosis" value={c.diagnosis} wide />
              <Field label="Doctor" value={c.doctor} wide />
              <Field label="Medical notes" value={c.notes} wide />
            </dl>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Treatment</CardTitle>
              <CardDescription>Episode summary</CardDescription>
            </CardHeader>
            <div className="space-y-3 px-5 pb-5 text-sm">
              <div className="flex items-start gap-2">
                <Stethoscope className="mt-0.5 h-4 w-4 text-sky-600" />
                <div>
                  <p className="font-semibold text-[var(--hb-ink)]">{c.treatmentType}</p>
                  <p className="text-xs text-[var(--hb-ink-muted)]">Primary procedure</p>
                </div>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-[var(--hb-ink-muted)]">
                  Procedures
                </p>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-[var(--hb-ink)]">
                  {c.procedures.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-2xl bg-slate-50 p-3 text-xs text-[var(--hb-ink-muted)] dark:bg-slate-900/50">
                Claim amount{" "}
                <span className="font-semibold text-[var(--hb-ink)]">
                  {formatCurrency(c.amount)}
                </span>{" "}
                · submitted {formatDate(c.submittedAt)}
              </div>
            </div>
          </Card>

          <ClaimDocuments
            claimId={claimId}
            canDecide={canDecide}
            canUpload={canDecide || role === "hospital_staff"}
          />
        </div>
      ) : null}

      {tab === "AI analysis" ? (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-1">
            <CardHeader>
              <CardTitle>Risk score</CardTitle>
              <CardDescription>Gradient boosting model, trained on sample data</CardDescription>
            </CardHeader>
            <div className="px-4 pb-6">
              <RiskGauge value={c.riskScore} level={c.riskLevel} />
              {outdated ? (
                <p className="mt-3 rounded-xl bg-amber-50 p-3 text-xs text-amber-950 dark:bg-amber-950/30 dark:text-amber-50">
                  This score was calculated by an earlier model. The current one gives {r.currentScore}%.
                  {canDecide ? " Press Rescore (ML) to update the score and reasons." : ""}
                </p>
              ) : null}
            </div>
          </Card>
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Why this score</CardTitle>
              <CardDescription>Reasons recorded when the claim was scored</CardDescription>
            </CardHeader>
            <ul className="space-y-2 px-5 pb-5">
              {(c.mlFindings?.length ? c.mlFindings : ["No reasons were recorded for this claim."]).map((text) => (
                <li
                  key={text}
                  className="rounded-2xl border border-slate-200/70 bg-white/70 px-3 py-2 text-sm text-[var(--hb-ink)] dark:border-slate-800 dark:bg-slate-950/40"
                >
                  {text}
                </li>
              ))}
            </ul>
            <div className="mx-5 mb-5 rounded-2xl border border-amber-200/70 bg-amber-50 p-4 text-sm text-amber-950 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-50">
              <p className="font-semibold">Suggested next step</p>
              <p className="mt-1">{nextStep}</p>
            </div>
          </Card>

          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle>Rule checks</CardTitle>
              <CardDescription>Run now against this claim and its policy. Documents and doctors are not checked.</CardDescription>
            </CardHeader>
            {review.isError ? (
              <p className="px-5 pb-5 text-sm text-rose-700 dark:text-rose-300">Could not run the checks.</p>
            ) : !r ? (
              <div className="px-5 pb-5">
                <Skeleton className="h-24" />
              </div>
            ) : (
              <ul className="grid gap-2 px-5 pb-5 sm:grid-cols-2">
                {r.checks.map((check) => {
                  const ok = check.status === "pass";
                  return (
                    <li
                      key={check.label}
                      className="flex items-start gap-3 rounded-2xl border border-slate-200/70 bg-white/70 px-3 py-2 text-sm dark:border-slate-800 dark:bg-slate-950/40"
                    >
                      <span
                        role="img"
                        aria-label={ok ? "Passed" : "Failed"}
                        className={`mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full text-xs font-bold ${
                          ok
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-100"
                            : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-100"
                        }`}
                      >
                        {ok ? "✓" : "!"}
                      </span>
                      <div>
                        <p className="font-semibold text-[var(--hb-ink)]">{check.label}</p>
                        <p className="text-[var(--hb-ink-muted)]">{check.detail}</p>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          {prices && r?.comparison ? (
            <Card className="lg:col-span-3">
              <CardHeader>
                <CardTitle>Cost comparison</CardTitle>
                <CardDescription>
                  This bill is {formatCurrency(c.amount)}. The typical price for {c.treatmentType} in the
                  model&apos;s sample training data is {formatCurrency(r.comparison.typicalAmount)}. Stay:{" "}
                  {r.comparison.stayDays} day(s), typically {r.comparison.typicalStayDays}.
                </CardDescription>
              </CardHeader>
              <div className="h-[260px] w-full px-2 pb-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={prices} margin={{ top: 10, right: 12, left: 24, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-slate-200/80 dark:stroke-slate-800" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v: number) => formatCurrency(v)} width={80} />
                    <Tooltip contentStyle={{ borderRadius: 12 }} formatter={(v) => formatCurrency(Number(v))} />
                    <Bar dataKey="amount" name="Amount" fill="#2563eb" radius={[10, 10, 0, 0]} maxBarSize={90} minPointSize={3} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          ) : null}
        </div>
      ) : null}

      {tab === "History" ? (
        <Card>
          <CardHeader>
            <CardTitle>Claim history</CardTitle>
            <CardDescription>Actions recorded for this claim, oldest first</CardDescription>
          </CardHeader>
          {review.isError ? (
            <p className="px-5 pb-5 text-sm text-rose-700 dark:text-rose-300">Could not load the history.</p>
          ) : !r ? (
            <div className="px-5 pb-5">
              <Skeleton className="h-24" />
            </div>
          ) : (
            <ol className="ml-6 space-y-4 border-l border-slate-200/80 pb-5 pr-4 dark:border-slate-800">
              {r.history.map((e, i) => (
                <li key={i} className="relative pl-5 text-sm">
                  <span className="absolute -left-[5px] top-1.5 h-2.5 w-2.5 rounded-full bg-sky-500 ring-4 ring-white dark:ring-slate-950" />
                  <p className="font-medium text-[var(--hb-ink)]">{e.action}</p>
                  <p className="text-xs text-[var(--hb-ink-muted)]">
                    {e.actor} · {e.at.includes("T") ? new Date(e.at).toLocaleString() : formatDate(e.at)}
                  </p>
                  {e.detail ? <p className="mt-0.5 text-xs text-[var(--hb-ink-muted)]">{e.detail}</p> : null}
                </li>
              ))}
            </ol>
          )}
        </Card>
      ) : null}
    </div>
  );
}

function Field({
  label,
  value,
  mono,
  wide,
}: {
  label: string;
  value: string;
  mono?: boolean;
  wide?: boolean;
}) {
  return (
    <div className={wide ? "sm:col-span-2" : ""}>
      <dt className="text-[11px] font-semibold uppercase tracking-wide text-[var(--hb-ink-muted)]">
        {label}
      </dt>
      <dd className={`mt-1 text-sm text-[var(--hb-ink)] ${mono ? "font-mono text-xs" : ""}`}>
        {value}
      </dd>
    </div>
  );
}
