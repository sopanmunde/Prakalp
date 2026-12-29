"use client";

import * as React from "react";
import { Check, Clock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";
import type { GroupDto } from "@/lib/backend-client";

const STAGES = [
  "Group Registration",
  "Student Submission",
  "Coordinator Verification",
  "Proposal Selection",
  "Guide Assignment",
  "Faculty Review",
  "HOD Final Approval",
];

function computeStageIndex(group: GroupDto): number {
  if (group.final_decision === "Approved" || group.workflow_stage === "Completed") return 7;
  const sel = group.projects.find((p) => p.is_selected || p.id === group.selected_proposal_id);
  if (sel?.guide_decision === "RECOMMENDED" || group.workflow_stage === "HOD Review") return 6;
  if (group.guide_allocations && group.guide_allocations.length > 0) return 5;
  if (group.selected_proposal_id || group.projects.some((p) => p.is_selected)) return 4;
  if (group.workflow_stage === "Coordinator Review") return 3;
  if (group.submitted_at || group.status === "SUBMITTED") return 2;
  return 1;
}

export function WorkflowTimelineCard({
  group,
  className,
}: {
  group: GroupDto;
  className?: string;
}) {
  const completedCount = computeStageIndex(group);
  const pct = Math.round((completedCount / STAGES.length) * 100);

  return (
    <Card className={cn("h-full gap-0 border-border py-0 shadow-xs", className)}>
      <CardHeader className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 pb-0">
        <div className="min-w-0 space-y-0.5">
          <CardTitle className="text-base font-semibold tracking-tight text-foreground">
            Approval Workflow Timeline
          </CardTitle>
        </div>
        <Badge variant="secondary" className="shrink-0 rounded-full font-mono text-xs tabular-nums">
          {completedCount} / {STAGES.length} steps
        </Badge>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-5 p-5">
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Approval Progress</span>
              <span className="font-mono font-semibold text-foreground tabular-nums">
                {pct}%
              </span>
            </div>
            <Progress value={pct} className="h-1.5" />
          </div>

          {/* Clean single-column vertical workflow rail */}
          <ol className="flex-1" aria-label="Approval workflow steps">
            {STAGES.map((stage, idx) => {
              const stepNum = idx + 1;
              const done =
                stepNum < completedCount ||
                (stepNum === completedCount && group.final_decision === "Approved");
              const current = stepNum === completedCount && !done;
              const isLast = idx === STAGES.length - 1;

              return (
                <li
                  key={stage}
                  className={cn("flex items-stretch gap-3", !isLast && "pb-3.5")}
                >
                  <div className="flex flex-col items-center">
                    <span
                      className={cn(
                        "flex size-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold tabular-nums",
                        done && "bg-[var(--chart-1)] text-primary-foreground",
                        current &&
                          "bg-[var(--chart-2)] text-white ring-4 ring-[var(--chart-2)]/20",
                        !done &&
                          !current &&
                          "bg-surface-muted text-muted-foreground"
                      )}
                    >
                      {done ? (
                        <Check className="size-3.5" />
                      ) : current ? (
                        <Clock className="size-3" />
                      ) : (
                        stepNum
                      )}
                    </span>
                    {!isLast && (
                      <span
                        aria-hidden="true"
                        className={cn(
                          "mt-1 w-[2px] flex-1 min-h-4 rounded-full",
                          done ? "bg-[var(--chart-1)]/55" : "bg-border"
                        )}
                      />
                    )}
                  </div>

                  <div className="flex min-w-0 flex-1 items-start justify-between gap-3 pt-0.5">
                    <div className="min-w-0">
                      <p
                        className={cn(
                          "truncate text-xs font-semibold leading-snug",
                          done || current ? "text-foreground" : "text-muted-foreground"
                        )}
                      >
                        {stage}
                      </p>
                      <p className="font-mono text-[11px] text-muted-foreground tabular-nums">
                        Step 0{stepNum}
                      </p>
                    </div>
                    <span
                      className={cn(
                        "shrink-0 text-[11px] font-medium",
                        done && "text-[var(--chart-1)]",
                        current && "text-[var(--chart-2)]",
                        !done && !current && "text-muted-foreground"
                      )}
                    >
                      {done ? "Completed" : current ? "In Progress" : "Upcoming"}
                    </span>
                  </div>
                </li>
              );
            })}
          </ol>

          {group.workflow_events && group.workflow_events.length > 0 && (
            <div className="space-y-2.5 border-t border-border/60 pt-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                Recent Activity
              </p>
              <div className="space-y-2">
                {group.workflow_events
                  .slice(-3)
                  .reverse()
                  .map((ev) => (
                    <div
                      key={ev.id}
                      className="flex items-start justify-between gap-3 border-l-2 border-[var(--chart-2)]/50 pl-3 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="font-medium text-foreground">{ev.stage}</p>
                        <p className="line-clamp-1 text-[11px] text-muted-foreground">
                          {ev.comment || ev.action}
                        </p>
                      </div>
                      <span className="shrink-0 font-mono text-[11px] text-muted-foreground tabular-nums">
                        {new Date(ev.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          )}
        </CardContent>
    </Card>
  );
}
