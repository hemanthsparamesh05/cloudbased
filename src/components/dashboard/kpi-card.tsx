"use client";

import { motion } from "framer-motion";
import type { KpiMetric } from "@/types";
import { Card } from "@/components/ui/card";

export function KpiCard({ metric }: { metric: KpiMetric }) {
  return (
    <motion.div
      className="group"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -4 }}
      transition={{ type: "spring", stiffness: 420, damping: 28 }}
    >
      <Card className="relative overflow-hidden p-4 lg:p-5">
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-sky-500/10 via-transparent to-indigo-500/10 opacity-0 transition-opacity duration-300 ease-out group-hover:opacity-100 dark:from-sky-400/5 dark:to-indigo-400/5" />
        <div className="flex items-start justify-between gap-3 min-w-0">
          <div className="min-w-0">
            <p className="text-xs font-medium text-[var(--hb-ink-muted)]">
              {metric.label}
            </p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-[var(--hb-ink)]">
              {metric.value}
            </p>
          </div>
        </div>
      </Card>
    </motion.div>
  );
}
