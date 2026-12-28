"use client";

import * as React from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Circle,
  FolderKanban,
  Globe,
  Lock,
  MessageCircle,
  MoreVertical,
  Pencil,
  Sparkles,
  Users,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Progress } from "@/components/ui/progress";
import { PdfPreviewDialog } from "@/components/dashboard/shared/pdf-preview-dialog";
import { SquircleIcon } from "@/components/dashboard/shared/icon-badge";
import { cn } from "@/lib/utils";

export interface AcademicProjectCardProps {
  id: string;
  title: string;
  subtitle?: string;
  abstract: string;
  domain?: string | null;
  status: string;
  preferenceOrder?: number | null;
  visibility?: string | null;
  isSelected?: boolean;
  pdfFileName?: string | null;
  pdfFileSize?: number | null;
  guideComment?: string | null;
  hodComment?: string | null;
  startDateLabel?: string;
  deadlineLabel?: string;
  completedSteps?: number;
  totalSteps?: number;
  memberInitials?: string[];
  memberCount?: number;
  commentCount?: number;
  badgeText?: string;
  manageHref?: string;
  borderless?: boolean;
}

function formatBytesShort(bytes?: number | null): string {
  if (!bytes) return "Pending";
  if (bytes < 1024) return `${bytes} B`;
  return `${Math.round(bytes / 1024)} KB`;
}

function getStageProgress(status: string, isSelected?: boolean): number {
  if (isSelected) return 100;
  const normalized = status.toUpperCase();
  if (normalized === "APPROVED") return 100;
  if (normalized === "UNDER_REVIEW" || normalized === "RECOMMENDED") return 75;
  if (normalized === "SUBMITTED") return 50;
  if (normalized === "CHANGES_REQUESTED") return 40;
  if (normalized === "REJECTED") return 100;
  return 25;
}

function getAccentStrip(status: string, isSelected?: boolean): string {
  if (isSelected) return "bg-[var(--chart-1)]";
  const normalized = status.toUpperCase();
  if (normalized === "APPROVED") return "bg-[var(--chart-1)]";
  if (
    normalized === "UNDER_REVIEW" ||
    normalized === "RECOMMENDED" ||
    normalized === "EVALUATED"
  ) {
    return "bg-[var(--chart-2)]";
  }
  if (normalized === "SUBMITTED") return "bg-primary";
  if (normalized === "CHANGES_REQUESTED") return "bg-[var(--chart-4)]";
  if (normalized === "REJECTED") return "bg-destructive";
  return "bg-muted-foreground/40";
}

export function AcademicProjectCard({
  id,
  title,
  subtitle,
  abstract,
  domain,
  status,
  preferenceOrder,
  visibility = "PRIVATE",
  isSelected = false,
  pdfFileName,
  pdfFileSize,
  guideComment,
  hodComment,
  startDateLabel,
  deadlineLabel,
  completedSteps,
  totalSteps,
  memberInitials = ["ST"],
  memberCount,
  commentCount,
  badgeText,
  manageHref = "/appform",
  borderless = false,
}: AcademicProjectCardProps) {
  const pct =
    completedSteps !== undefined && totalSteps && totalSteps > 0
      ? Math.round((completedSteps / totalSteps) * 100)
      : getStageProgress(status, isSelected);

  const stepsDone = completedSteps ?? Math.round((pct / 100) * 4);
  const stepsTotal = totalSteps ?? 4;
  const commentsTotal =
    commentCount ?? [guideComment, hodComment].filter(Boolean).length;
  const membersTotal = memberCount ?? memberInitials.length;
  const statusLabel = status.replaceAll("_", " ");
  const isPublic = visibility?.toUpperCase() === "PUBLIC";
  const pillLabel =
    badgeText ??
    (isSelected ? "Selected" : `Pref #${preferenceOrder ?? 1}`);

  const checklistItems = [
    { label: "Abstract & Domain", done: Boolean(abstract && domain) },
    { label: "Proposal PDF", done: Boolean(pdfFileName) },
    { label: "Guide Assigned", done: subtitle != null ? (!subtitle.includes("Unassigned") && !subtitle.includes("Not assigned")) : false },
    { label: "HOD Approved", done: status.toUpperCase() === "APPROVED" },
  ];
  const checklistDoneCount = checklistItems.filter((item) => item.done).length;

  return (
    <Card
      className={cn(
        "group relative flex h-full flex-col justify-between py-0",
        borderless
          ? "rounded-none border-0 bg-transparent shadow-none"
          : "overflow-hidden rounded-xl border border-border bg-card shadow-xs transition-colors duration-200 hover:border-foreground/25"
      )}
    >
      <CardContent
        className={cn(
          "flex h-full flex-col justify-between gap-5",
          borderless ? "p-0" : "p-5"
        )}
      >
        {/* Top Section */}
        <div className="space-y-5">
          {/* Header Row */}
          <div className="flex items-start justify-between gap-3">
            <div className="flex min-w-0 items-center gap-3">
              <SquircleIcon
                icon={isSelected ? CheckCircle2 : FolderKanban}
                tone={isSelected ? "emerald" : "blue"}
                size="md"
              />
              <div className="min-w-0 space-y-0.5">
                <p className="truncate text-sm font-semibold leading-snug text-foreground">
                  {title}
                </p>
                {subtitle ? (
                  <p className="truncate text-xs text-muted-foreground">
                    {subtitle}
                  </p>
                ) : null}
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1.5">
              <Badge
                variant="outline"
                className={cn(
                  "hidden gap-1 rounded-full text-[11px] sm:inline-flex",
                  isPublic
                    ? "border-[var(--chart-2)]/30 bg-[var(--chart-2)]/10 text-[var(--chart-2)]"
                    : "border-[var(--chart-4)]/30 bg-[var(--chart-4)]/10 text-[var(--chart-4)]"
                )}
              >
                {isPublic ? <Globe className="size-3" /> : <Lock className="size-3" />}
                {visibility}
              </Badge>

              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="size-8 shrink-0 text-muted-foreground hover:text-foreground"
                    aria-label="Project options"
                  >
                    <MoreVertical className="size-4" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem asChild>
                    <Link href={manageHref}>Open in Wizard</Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link href="/dashboard/student?view=public-projects">
                      Browse Public Projects
                    </Link>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </div>

          {/* Single Clean Key-Facts Row (Zero duplicate labels) */}
          <div className="grid grid-cols-2 gap-x-4 gap-y-3 border-t border-border/60 pt-4 text-xs sm:grid-cols-4">
            <div className="min-w-0">
              <p className="text-[11px] text-muted-foreground">Preference</p>
              <p className="mt-0.5 font-semibold text-foreground tabular-nums">
                #{preferenceOrder ?? 1}
              </p>
            </div>
            <div className="min-w-0">
              <p className="text-[11px] text-muted-foreground">Domain</p>
              <p className="mt-0.5 truncate font-semibold text-foreground">
                {domain || "General"}
              </p>
            </div>
            <div className="min-w-0">
              <p className="text-[11px] text-muted-foreground">Selection</p>
              <p className="mt-0.5 truncate font-semibold text-foreground">
                {isSelected ? "Primary Pick" : "Candidate"}
              </p>
            </div>
            <div className="min-w-0">
              <p className="text-[11px] text-muted-foreground">
                {deadlineLabel ? "Edit Window" : startDateLabel ? "Submitted" : "PDF Status"}
              </p>
              <p
                className={cn(
                  "mt-0.5 truncate font-semibold",
                  !deadlineLabel && !startDateLabel && !pdfFileName
                    ? "text-[var(--chart-4)]"
                    : "text-foreground"
                )}
              >
                {deadlineLabel ??
                  startDateLabel ??
                  (pdfFileName ? formatBytesShort(pdfFileSize) : "Pending PDF")}
              </p>
            </div>
          </div>

          {/* Abstract (standalone cards only) */}
          {!borderless && (
            <p className="line-clamp-2 text-xs leading-relaxed text-muted-foreground">
              {abstract}
            </p>
          )}

          {borderless && (
            <>
              {/* Proposal Verification Checklist directly on card surface */}
              <div className="space-y-2.5 border-t border-border/60 pt-4">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="font-semibold uppercase tracking-wider text-muted-foreground">
                    Proposal Checklist
                  </span>
                  <span className="font-mono font-medium text-foreground tabular-nums">
                    {checklistDoneCount} / {checklistItems.length} Complete
                  </span>
                </div>
                <div className="grid grid-cols-1 gap-x-4 gap-y-2 text-xs sm:grid-cols-2">
                  {checklistItems.map((item) => (
                    <div key={item.label} className="flex items-center gap-2 py-0.5">
                      {item.done ? (
                        <CheckCircle2 className="size-4 shrink-0 text-[var(--chart-1)]" />
                      ) : (
                        <Circle className="size-4 shrink-0 text-muted-foreground/60" />
                      )}
                      <span
                        className={cn(
                          "truncate text-xs font-medium",
                          item.done ? "text-foreground" : "text-muted-foreground"
                        )}
                      >
                        {item.label}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex flex-wrap items-center gap-2 pt-0.5">
                <Button size="sm" className="h-8 gap-1.5 text-xs" asChild>
                  <Link href={manageHref}>
                    <Pencil className="size-3.5" />
                    Edit in Wizard
                  </Link>
                </Button>
                <Button size="sm" variant="outline" className="h-8 gap-1.5 text-xs" asChild>
                  <Link href="/dashboard/student?view=group">
                    <Users className="size-3.5" />
                    Team Details
                  </Link>
                </Button>
                <Button size="sm" variant="outline" className="h-8 gap-1.5 text-xs" asChild>
                  <Link href="/dashboard/student?view=feedback">
                    <MessageCircle className="size-3.5" />
                    Feedback ({commentsTotal})
                  </Link>
                </Button>
              </div>
            </>
          )}

          {(guideComment || hodComment) && (
            <div className="space-y-1.5 border-t border-border/60 pt-3">
              {guideComment && (
                <p className="line-clamp-1 border-l-2 border-[var(--chart-2)]/60 py-0.5 pl-2.5 text-xs text-muted-foreground">
                  <span className="font-medium text-foreground">Guide:</span>{" "}
                  {guideComment}
                </p>
              )}
              {hodComment && (
                <p className="line-clamp-1 border-l-2 border-[var(--chart-1)]/60 py-0.5 pl-2.5 text-xs text-muted-foreground">
                  <span className="font-medium text-foreground">HOD:</span>{" "}
                  {hodComment}
                </p>
              )}
            </div>
          )}
        </div>

        {/* Bottom Progress & Footer Section */}
        <div className="space-y-3 border-t border-border/60 pt-4">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="inline-flex items-center gap-2 font-medium text-foreground">
              <span
                className={cn(
                  "size-2 rounded-full",
                  getAccentStrip(status, isSelected)
                )}
              />
              {statusLabel}
            </span>
            <Badge
              variant={isSelected ? "default" : "secondary"}
              className={cn(
                "gap-1 rounded-full text-[11px]",
                isSelected && "bg-[var(--chart-1)] text-primary-foreground hover:bg-[var(--chart-1)]"
              )}
            >
              {isSelected && <Sparkles className="size-3" />}
              {pillLabel}
            </Badge>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span className="tabular-nums">
                Workflow: {stepsDone}/{stepsTotal}
              </span>
              <span className="font-mono font-semibold text-foreground tabular-nums">
                {pct}% Completed
              </span>
            </div>
            <Progress value={pct} className="h-1.5" />
          </div>

          <div className="flex items-center justify-between gap-2 pt-0.5">
            <div className="flex items-center gap-2.5">
              <div className="flex -space-x-2">
                {memberInitials.slice(0, 3).map((initials, idx) => (
                  <span
                    key={`${initials}-${idx}`}
                    className="inline-flex size-7 items-center justify-center rounded-full border-2 border-card bg-surface-muted text-[11px] font-semibold text-foreground"
                  >
                    {initials}
                  </span>
                ))}
              </div>
              <span className="text-xs text-muted-foreground">
                {membersTotal} member{membersTotal === 1 ? "" : "s"}
              </span>
            </div>

            <div className="flex items-center gap-2.5">
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground tabular-nums">
                <MessageCircle className="size-3.5" />
                {commentsTotal}
              </span>
              <PdfPreviewDialog
                projectId={id}
                projectTitle={title}
                fileName={pdfFileName}
                fileSize={pdfFileSize}
              />
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
