"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import {
  deleteDocument,
  downloadDocument,
  fetchClaimDocuments,
  uploadClaimDocument,
  verifyDocument,
} from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

const DOC_TYPES: Record<string, string> = {
  bill: "Hospital bill",
  discharge_summary: "Discharge summary",
  prescription: "Prescription",
  lab_report: "Lab report",
  imaging: "Imaging",
  general: "Other",
};

// Same limits as the server, checked here to save a pointless upload.
const MAX_BYTES = 15 * 1024 * 1024;
const ACCEPT = ".pdf,.jpg,.jpeg,.png,.webp,.doc,.docx";

export function ClaimDocuments({
  claimId,
  canUpload,
  canDecide,
}: {
  claimId: string;
  canUpload: boolean;
  canDecide: boolean;
}) {
  const queryClient = useQueryClient();
  const [docType, setDocType] = useState("bill");
  const [busy, setBusy] = useState(false);
  const documents = useQuery({
    queryKey: ["claim", claimId, "documents"],
    queryFn: () => fetchClaimDocuments(claimId),
  });

  async function act(run: () => Promise<void>, done?: string) {
    setBusy(true);
    try {
      await run();
      await queryClient.invalidateQueries({ queryKey: ["claim", claimId] });
      if (done) toast.success(done);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "That didn't work");
    } finally {
      setBusy(false);
    }
  }

  function upload(input: HTMLInputElement) {
    const file = input.files?.[0];
    input.value = ""; // lets the same file be chosen again
    if (!file) return;
    if (file.size > MAX_BYTES) {
      toast.error("The file is larger than 15 MB.");
      return;
    }
    void act(() => uploadClaimDocument(claimId, file, docType), `${file.name} uploaded`);
  }

  return (
    <Card className="lg:col-span-3">
      <CardHeader>
        <CardTitle>Uploaded documents</CardTitle>
        <CardDescription>PDF, image or Word files, up to 15 MB</CardDescription>
      </CardHeader>
      <div className="space-y-3 px-5 pb-5 text-sm">
        {canUpload ? (
          <div className="flex flex-wrap items-center gap-2">
            <select
              className="h-10 rounded-xl border border-slate-200/90 bg-white/90 px-3 text-sm dark:border-slate-700 dark:bg-slate-950/60"
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              aria-label="Document type"
            >
              {Object.entries(DOC_TYPES).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <input
              type="file"
              accept={ACCEPT}
              disabled={busy}
              onChange={(e) => upload(e.target)}
              aria-label="Upload a document"
              className="text-sm file:mr-3 file:rounded-xl file:border-0 file:bg-sky-600 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white"
            />
          </div>
        ) : null}
        {documents.isError ? (
          <p className="text-rose-700 dark:text-rose-300">Could not load documents.</p>
        ) : documents.isLoading ? (
          <Skeleton className="h-10" />
        ) : documents.data?.length ? (
          <ul className="grid gap-2 lg:grid-cols-2">
            {documents.data.map((d) => (
              <li
                key={d.id}
                className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200/70 p-3 dark:border-slate-800"
              >
                <FileText className="h-5 w-5 shrink-0 text-sky-600" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold text-[var(--hb-ink)]">{d.filename}</p>
                  <p className="text-xs text-[var(--hb-ink-muted)]">
                    {DOC_TYPES[d.docType] ?? d.docType} · {d.uploadedBy} · {formatDate(d.createdAt)}
                  </p>
                </div>
                <Badge tone={d.verified ? "success" : "default"}>
                  {d.verified ? "Verified" : "Not verified"}
                </Badge>
                <div className="flex gap-1">
                  <Button
                    type="button"
                    variant="secondary"
                    className="h-9 w-9 rounded-xl p-0"
                    aria-label={`Download ${d.filename}`}
                    title="Download"
                    onClick={() =>
                      void downloadDocument(d.id, d.filename).catch(() => toast.error("Download failed"))
                    }
                  >
                    <Download className="h-4 w-4" />
                  </Button>
                  {canDecide && !d.verified ? (
                    <Button
                      type="button"
                      variant="secondary"
                      className="h-9 w-9 rounded-xl p-0"
                      aria-label={`Mark ${d.filename} verified`}
                      title="Mark verified"
                      disabled={busy}
                      onClick={() => void act(() => verifyDocument(d.id), "Marked verified")}
                    >
                      <ShieldCheck className="h-4 w-4" />
                    </Button>
                  ) : null}
                  {canDecide ? (
                    <Button
                      type="button"
                      variant="secondary"
                      className="h-9 w-9 rounded-xl p-0"
                      aria-label={`Delete ${d.filename}`}
                      title="Delete"
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm(`Delete ${d.filename}? This can't be undone.`)) {
                          void act(() => deleteDocument(d.id), "Document deleted");
                        }
                      }}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-[var(--hb-ink-muted)]">No documents have been uploaded for this claim.</p>
        )}
      </div>
    </Card>
  );
}
