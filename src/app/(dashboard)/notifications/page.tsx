"use client";

import Link from "next/link";
import { claimLink, useNotifications } from "@/lib/use-notifications";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export default function NotificationsPage() {
  const { items, unread, markRead, isLoading, isError } = useNotifications();
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--hb-ink)]">
            Notifications
          </h1>
          <p className="text-sm text-[var(--hb-ink-muted)]">
            High-risk submissions, claim decisions and uploaded documents. {unread} unread.
          </p>
        </div>
        {unread ? (
          <Button type="button" variant="secondary" className="rounded-xl" onClick={() => void markRead()}>
            Mark all read
          </Button>
        ) : null}
      </div>
      <div className="grid gap-3">
        {isError ? (
          <p className="text-sm text-rose-700 dark:text-rose-300">Could not load notifications.</p>
        ) : isLoading ? (
          Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-24" />)
        ) : items.length === 0 ? (
          <Card className="p-6 text-sm text-[var(--hb-ink-muted)]">No notifications yet.</Card>
        ) : (
          items.map((n) => {
            const link = claimLink(n.body);
            return (
              <Card key={n.id} className={n.read ? "opacity-60" : ""}>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle className="text-base">{n.title}</CardTitle>
                    <Badge
                      tone={
                        n.priority === "high" ? "danger" : n.priority === "medium" ? "warning" : "default"
                      }
                    >
                      {n.priority} priority
                    </Badge>
                  </div>
                  <CardDescription>{new Date(n.createdAt).toLocaleString()}</CardDescription>
                </CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2 px-5 pb-5 text-sm">
                  <p className="text-[var(--hb-ink-muted)]">{n.body}</p>
                  {link ? (
                    <Link
                      href={link}
                      className="font-semibold text-sky-700 hover:underline dark:text-sky-300"
                      onClick={() => {
                        if (!n.read) void markRead([n.id]);
                      }}
                    >
                      Open claim
                    </Link>
                  ) : null}
                </div>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}
