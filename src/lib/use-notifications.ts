"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { fetchNotifications, markNotificationsRead } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";

/** One shared source for the bell, the sidebar badge and the notifications page. */
export function useNotifications() {
  const userId = useAuthStore((s) => s.user?.id);
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: ["notifications", userId],
    queryFn: fetchNotifications,
    enabled: Boolean(userId),
    refetchInterval: 20_000,
  });
  const items = query.data ?? [];

  async function markRead(ids?: string[]) {
    try {
      await markNotificationsRead(ids);
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
    } catch {
      toast.error("Could not mark as read");
    }
  }

  return { ...query, items, unread: items.filter((n) => !n.read).length, markRead };
}

/** The claim a notification is about, if it names one. */
export function claimLink(body: string): string | null {
  const id = body.match(/CLM-IN-[A-Za-z0-9-]*[A-Za-z0-9]/)?.[0];
  return id ? `/claim/${id}` : null;
}
