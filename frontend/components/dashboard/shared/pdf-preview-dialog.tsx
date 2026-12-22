"use client";

import * as React from "react";
import { CheckCheck, Download, Eye, FileText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";

const CHECKLIST_ITEMS = [
  { key: "problem", label: "Problem statement & scope clear" },
  { key: "methodology", label: "Methodology & tech stack valid" },
  { key: "architecture", label: "System architecture & workflow" },
  { key: "feasibility", label: "Timeline & resource feasibility" },
  { key: "references", label: "Formatting & references complete" },
] as const;

interface PdfPreviewDialogProps {
  projectId: string;
  projectTitle: string;
  fileName?: string | null;
  fileSize?: number | null;
  triggerLabel?: string;
  showReviewerChecklist?: boolean;
}

function formatBytes(bytes?: number | null): string {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

export function PdfPreviewDialog({
  projectId,
  projectTitle,
  fileName,
  fileSize,
  triggerLabel = "Preview PDF",
  showReviewerChecklist = true,
}: PdfPreviewDialogProps) {
  const [open, setOpen] = React.useState(false);
  const [checks, setChecks] = React.useState<Record<string, boolean>>({});
  const previewUrl = `/api/backend/projects/${projectId}/pdf`;
  const downloadUrl = `/api/backend/projects/${projectId}/pdf?download=true`;

  if (!fileName) {
    return (
      <Badge variant="outline" className="text-xs text-muted-foreground">
        No PDF uploaded
      </Badge>
    );
  }

  const allChecked = CHECKLIST_ITEMS.every((item) => Boolean(checks[item.key]));

  function markAllValid() {
    const next: Record<string, boolean> = {};
    for (const item of CHECKLIST_ITEMS) {
      next[item.key] = true;
    }
    setChecks(next);
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm" variant="outline" className="h-7 gap-1.5 text-xs">
          <Eye className="size-3.5" />
          {triggerLabel}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-5xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-base">
            <FileText className="size-4 text-primary" />
            <span className="truncate">{projectTitle}</span>
          </DialogTitle>
          <DialogDescription className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span>
              {fileName} {fileSize ? `(${formatBytes(fileSize)})` : ""}
            </span>
            <Button size="sm" variant="outline" className="h-7 text-xs" asChild>
              <a href={downloadUrl} download={fileName}>
                <Download className="mr-1.5 size-3.5" />
                Download PDF
              </a>
            </Button>
          </DialogDescription>
        </DialogHeader>
        <div className={showReviewerChecklist ? "grid gap-4 lg:grid-cols-[1fr_260px]" : ""}>
          <div className="h-[70vh] w-full overflow-hidden rounded-lg border bg-muted/30">
            {open && (
              <iframe
                src={previewUrl}
                title={`PDF Preview - ${projectTitle}`}
                className="h-full w-full border-0"
              />
            )}
          </div>
          {showReviewerChecklist && (
            <div className="flex flex-col justify-between rounded-lg border bg-card p-3 space-y-4">
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold">Reviewer Checklist</p>
                  <Badge variant={allChecked ? "default" : "secondary"} className="text-[10px]">
                    {CHECKLIST_ITEMS.filter((i) => checks[i.key]).length}/{CHECKLIST_ITEMS.length}
                  </Badge>
                </div>
                <div className="space-y-2.5">
                  {CHECKLIST_ITEMS.map((item) => (
                    <div key={item.key} className="flex items-start gap-2">
                      <Checkbox
                        id={`chk-${projectId}-${item.key}`}
                        checked={Boolean(checks[item.key])}
                        onCheckedChange={(v) =>
                          setChecks((prev) => ({ ...prev, [item.key]: Boolean(v) }))
                        }
                      />
                      <Label
                        htmlFor={`chk-${projectId}-${item.key}`}
                        className="cursor-pointer text-xs leading-snug font-normal"
                      >
                        {item.label}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
              <Button
                type="button"
                size="sm"
                variant={allChecked ? "secondary" : "default"}
                className="w-full"
                onClick={markAllValid}
              >
                <CheckCheck className="mr-1.5 size-3.5" />
                {allChecked ? "All Sections Verified" : "Mark All Valid"}
              </Button>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
