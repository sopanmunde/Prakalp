"use client";

import * as React from "react";
import { Check, ChevronLeft, ChevronRight } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

export const LIFECYCLE_STAGES = [
  { id: 0, label: "Setup", responsible: "Admin", description: "Institution setup, departments, and academic years" },
  { id: 1, label: "Group Formation", responsible: "Students / Coordinator", description: "Students form or join project groups" },
  { id: 2, label: "Proposal", responsible: "Group Leader / Mentor", description: "Project topic proposal submitted" },
  { id: 3, label: "HOD Approval", responsible: "HOD", description: "Department head reviews and approves proposal" },
  { id: 4, label: "Execution", responsible: "Students / Mentor", description: "Project work in progress under faculty guidance" },
  { id: 5, label: "Review Round", responsible: "HOD / Mentor / Panel", description: "Project review and evaluation" },
  { id: 6, label: "Marks Finalization", responsible: "Coordinator / HOD", description: "Marks compiled and locked" },
  { id: 7, label: "Publication", responsible: "Principal", description: "Final results published" },
] as const;

export type LifecycleStageId = (typeof LIFECYCLE_STAGES)[number]["id"];

export const STAGE_STATUS_LABELS: Record<string, string> = {
  "not-started": "Not Started",
  "in-progress": "In Progress",
  "pending-review": "Pending Review",
  approved: "Approved",
  "changes-requested": "Changes Requested",
  overdue: "Overdue",
  locked: "Locked",
  published: "Published",
  closed: "Closed",
};

const STAGE_BADGE_STYLES: Record<string, string> = {
  "not-started": "border-border bg-surface-muted text-muted-foreground",
  "in-progress": "border-[var(--chart-2)]/30 bg-[var(--chart-2)]/12 text-[var(--chart-2)]",
  "pending-review": "border-[var(--chart-4)]/30 bg-[var(--chart-4)]/12 text-[var(--chart-4)]",
  approved: "border-[var(--chart-1)]/30 bg-[var(--chart-1)]/12 text-[var(--chart-1)]",
  "changes-requested": "border-destructive/30 bg-destructive/12 text-destructive",
  overdue: "border-destructive/30 bg-destructive/12 text-destructive",
  locked: "border-[var(--chart-4)]/30 bg-[var(--chart-4)]/12 text-[var(--chart-4)]",
  published: "border-[var(--chart-1)]/30 bg-[var(--chart-1)]/12 text-[var(--chart-1)]",
  closed: "border-border bg-surface-muted text-muted-foreground",
};

const STAGE_TILE_STYLES: Record<string, string> = {
  "not-started": "bg-surface-muted text-muted-foreground",
  "in-progress": "bg-[var(--chart-2)]/15 text-[var(--chart-2)]",
  "pending-review": "bg-[var(--chart-4)]/15 text-[var(--chart-4)]",
  approved: "bg-[var(--chart-1)]/15 text-[var(--chart-1)]",
  "changes-requested": "bg-destructive/15 text-destructive",
  overdue: "bg-destructive/15 text-destructive",
  locked: "bg-[var(--chart-4)]/15 text-[var(--chart-4)]",
  published: "bg-[var(--chart-1)]/15 text-[var(--chart-1)]",
  closed: "bg-surface-muted text-muted-foreground",
};

interface LifecycleStepperProps {
  currentStage: number;
  stageStatuses: Record<number, string>;
  className?: string;
}

export function ProjectLifecycleStepper({
  currentStage,
  stageStatuses,
  className,
}: LifecycleStepperProps) {
  const clampedStage = Math.max(0, Math.min(LIFECYCLE_STAGES.length - 1, currentStage));
  const [selectedStage, setSelectedStage] = React.useState<number>(clampedStage);
  const progressValue = Math.round(((clampedStage + 1) / LIFECYCLE_STAGES.length) * 100);
  const inspectedMeta = LIFECYCLE_STAGES[selectedStage] ?? LIFECYCLE_STAGES[clampedStage];
  const inspectedStatus =
    stageStatuses[inspectedMeta.id] ??
    (selectedStage < clampedStage
      ? "approved"
      : selectedStage === clampedStage
        ? "in-progress"
        : "not-started");

  const handleKeyDown = (e: React.KeyboardEvent, idx: number) => {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      setSelectedStage(Math.min(LIFECYCLE_STAGES.length - 1, idx + 1));
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      setSelectedStage(Math.max(0, idx - 1));
    }
  };

  return (
    <Card className={cn("gap-0 border-border py-0 shadow-xs", className)}>
      <CardHeader className="px-5 pt-5 pb-0">
        <CardTitle className="text-base font-semibold tracking-tight text-foreground">
          Project Lifecycle
        </CardTitle>
      </CardHeader>

      <CardContent className="space-y-5 p-5">
          {/* Progress header */}
          <div className="flex flex-wrap items-center justify-end gap-3 text-xs">
            <div className="flex items-center gap-2.5">
              <span className="font-mono font-semibold text-foreground tabular-nums">
                {progressValue}% Complete
              </span>
              <Progress value={progressValue} className="hidden h-1.5 w-28 sm:block" />
            </div>
          </div>

          {/* 8-Stage Responsive Rail */}
          <TooltipProvider delayDuration={150}>
            <div
              role="tablist"
              aria-label="Project Lifecycle Stages"
              className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8"
            >
              {LIFECYCLE_STAGES.map((stage, idx) => {
                const isCompleted = idx < clampedStage;
                const isCurrent = idx === clampedStage;
                const isSelected = idx === selectedStage;
                const status =
                  stageStatuses[stage.id] ??
                  (isCompleted ? "approved" : isCurrent ? "in-progress" : "not-started");

                return (
                  <Tooltip key={stage.id}>
                    <TooltipTrigger asChild>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={isSelected}
                        onClick={() => setSelectedStage(idx)}
                        onKeyDown={(e) => handleKeyDown(e, idx)}
                        className={cn(
                          "group flex min-w-0 flex-col gap-2.5 rounded-lg p-2.5 text-left outline-none transition-colors duration-150 focus-visible:ring-[3px] focus-visible:ring-ring/50",
                          isSelected
                            ? "bg-surface-muted"
                            : "hover:bg-surface-muted/60"
                        )}
                      >
                        <div className="flex items-center gap-2">
                          <span
                            className={cn(
                              "flex size-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold tabular-nums transition-transform duration-150 group-hover:scale-105",
                              isCompleted &&
                                "bg-[var(--chart-1)] text-primary-foreground",
                              isCurrent &&
                                "bg-[var(--chart-2)] text-white ring-4 ring-[var(--chart-2)]/20",
                              !isCompleted &&
                                !isCurrent &&
                                "bg-surface-muted text-muted-foreground"
                            )}
                          >
                            {isCompleted ? <Check className="size-3.5" /> : idx + 1}
                          </span>
                          <span
                            aria-hidden="true"
                            className={cn(
                              "h-[2px] flex-1 rounded-full transition-colors",
                              isCompleted || isCurrent
                                ? "bg-[var(--chart-1)]/55"
                                : "bg-border"
                            )}
                          />
                        </div>
                        <div className="min-w-0 space-y-0.5">
                          <p className="truncate font-mono text-[11px] text-muted-foreground tabular-nums">
                            0{idx + 1} · {stage.responsible.split("/")[0].trim()}
                          </p>
                          <p
                            className={cn(
                              "truncate text-xs font-semibold leading-snug",
                              isSelected || isCurrent
                                ? "text-foreground"
                                : "text-foreground/80"
                            )}
                          >
                            {stage.label}
                          </p>
                        </div>
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side="top" className="max-w-xs">
                      <p className="text-xs font-semibold">
                        0{idx + 1} · {stage.label}
                      </p>
                      <p className="text-xs opacity-90">{stage.description}</p>
                      <p className="mt-0.5 text-[11px] opacity-75">
                        Owner: {stage.responsible} · {STAGE_STATUS_LABELS[status] ?? status}
                      </p>
                    </TooltipContent>
                  </Tooltip>
                );
              })}
            </div>
          </TooltipProvider>

          {/* Stage Inspector (directly on card surface) */}
          <div className="flex flex-col justify-between gap-4 border-t border-border/60 pt-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 items-start gap-3">
              <div
                className={cn(
                  "flex size-10 shrink-0 items-center justify-center rounded-xl font-mono text-xs font-semibold tabular-nums",
                  STAGE_TILE_STYLES[inspectedStatus] ?? STAGE_TILE_STYLES["not-started"]
                )}
              >
                0{selectedStage + 1}
              </div>
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-foreground">
                    Stage 0{selectedStage + 1}: {inspectedMeta.label}
                  </p>
                  <Badge
                    variant="outline"
                    className={cn("rounded-full text-[11px]", STAGE_BADGE_STYLES[inspectedStatus])}
                  >
                    {STAGE_STATUS_LABELS[inspectedStatus] ?? inspectedStatus}
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground">
                  {inspectedMeta.description} · Owner:{" "}
                  <span className="font-medium text-foreground">
                    {inspectedMeta.responsible}
                  </span>
                </p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1.5 self-end sm:self-center">
              <Button
                type="button"
                variant="outline"
                size="icon"
                className="size-8"
                aria-label="Previous lifecycle stage"
                disabled={selectedStage === 0}
                onClick={() => setSelectedStage((s) => Math.max(0, s - 1))}
              >
                <ChevronLeft className="size-4" />
              </Button>
              <span className="min-w-[3.25rem] text-center font-mono text-xs text-muted-foreground tabular-nums">
                {selectedStage + 1} / {LIFECYCLE_STAGES.length}
              </span>
              <Button
                type="button"
                variant="outline"
                size="icon"
                className="size-8"
                aria-label="Next lifecycle stage"
                disabled={selectedStage === LIFECYCLE_STAGES.length - 1}
                onClick={() =>
                  setSelectedStage((s) => Math.min(LIFECYCLE_STAGES.length - 1, s + 1))
                }
              >
                <ChevronRight className="size-4" />
              </Button>
            </div>
          </div>
        </CardContent>
    </Card>
  );
}
