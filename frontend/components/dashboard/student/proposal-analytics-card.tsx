"use client";

import * as React from "react";
import { Bar, BarChart, CartesianGrid, Cell, XAxis, YAxis } from "recharts";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import type { GroupDto } from "@/lib/backend-client";

interface ProposalAnalyticsCardProps {
  group: GroupDto;
  taskProgress: number;
  completedTasks: number;
  totalTasks: number;
  workflowPct: number;
  borderless?: boolean;
}

const chartConfig = {
  readiness: {
    label: "Completion",
    color: "var(--chart-1)",
  },
} satisfies ChartConfig;

function MiniRing({
  percent,
  color,
}: {
  percent: number;
  color: string;
}) {
  const r = 15;
  const c = 2 * Math.PI * r;
  const offset = c - (c * Math.max(0, Math.min(100, percent))) / 100;

  return (
    <div className="relative flex size-10 shrink-0 items-center justify-center">
      <svg className="size-10 -rotate-90" viewBox="0 0 38 38" aria-hidden="true">
        <circle
          cx="19"
          cy="19"
          r={r}
          strokeWidth="3.2"
          fill="none"
          className="stroke-muted"
        />
        <circle
          cx="19"
          cy="19"
          r={r}
          strokeWidth="3.2"
          fill="none"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
          style={{ stroke: color }}
          className="transition-all duration-500"
        />
      </svg>
      <span className="absolute font-mono text-[10px] font-semibold tabular-nums text-foreground">
        {percent}%
      </span>
    </div>
  );
}

export function ProposalAnalyticsCard({
  group,
  taskProgress,
  completedTasks,
  totalTasks,
  workflowPct,
  borderless = false,
}: ProposalAnalyticsCardProps) {
  const totalProposals = group.projects.length;
  const pdfCount = group.projects.filter((p) => Boolean(p.pdf_file_name)).length;
  const selectedCount = group.projects.filter((p) => p.is_selected).length;
  const pdfPct = totalProposals > 0 ? Math.round((pdfCount / totalProposals) * 100) : 0;
  const proposalPct = Math.min(100, Math.round((totalProposals / 3) * 100));
  const memberPct = Math.min(
    100,
    Math.round((group.members.length / Math.max(1, group.max_members)) * 100)
  );

  const readinessScore = Math.round(
    workflowPct * 0.45 + proposalPct * 0.25 + pdfPct * 0.15 + taskProgress * 0.15
  );

  const guideAssigned = Boolean(group.guide_allocations && group.guide_allocations.length > 0);
  const hodApproved = group.final_decision === "Approved";

  const barData = [
    { stage: "Team", readiness: memberPct, fill: "var(--chart-1)" },
    { stage: "Draft", readiness: proposalPct, fill: "var(--chart-2)" },
    { stage: "PDF", readiness: pdfPct, fill: "var(--chart-3)" },
    { stage: "Guide", readiness: guideAssigned ? 100 : workflowPct, fill: "var(--chart-1)" },
    { stage: "Tasks", readiness: taskProgress, fill: "var(--chart-4)" },
    { stage: "HOD", readiness: hodApproved ? 100 : readinessScore, fill: "var(--chart-2)" },
  ];

  const metrics = [
    {
      label: "Approval Workflow",
      sub: group.workflow_stage ?? "Draft",
      pct: workflowPct,
      pill: `${workflowPct}%`,
      color: "var(--chart-1)",
    },
    {
      label: "Proposals Submitted",
      sub: `${totalProposals} of 3 tracks`,
      pct: proposalPct,
      pill: `${totalProposals}/3`,
      color: "var(--chart-2)",
    },
    {
      label: "PDF Uploads",
      sub: `${pdfCount} attached`,
      pct: pdfPct,
      pill: `${pdfCount}/${totalProposals || 1}`,
      color: "var(--chart-3)",
    },
    {
      label: "Milestone Tasks",
      sub: `${completedTasks}/${totalTasks} completed`,
      pct: taskProgress,
      pill: `${selectedCount} selected`,
      color: "var(--chart-4)",
    },
  ];

  return (
    <Card
      className={
        borderless
          ? "flex h-full flex-col justify-between rounded-none border-0 bg-transparent py-0 shadow-none"
          : "flex h-full flex-col justify-between rounded-xl border border-border bg-card py-0 shadow-xs"
      }
    >
      <CardContent
        className={
          borderless
            ? "flex h-full flex-col justify-between gap-5 p-0"
            : "flex h-full flex-col justify-between gap-5 p-5"
        }
      >
        {/* Top Hero Score + Bar Comparison Chart */}
        <div className="space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-xs font-medium text-muted-foreground">
                Proposal Readiness Analytics
              </p>
              <div className="mt-0.5 flex items-baseline gap-2">
                <span className="font-mono text-2xl font-semibold tracking-tight text-foreground tabular-nums">
                  {readinessScore}%
                </span>
                <span className="text-xs text-muted-foreground">
                  vs 100% target
                </span>
              </div>
            </div>
            <Badge
              variant="secondary"
              className="rounded-full font-mono text-[11px] font-medium tabular-nums"
            >
              {pdfCount > 0 ? "PDF Ready" : "Needs PDF"}
            </Badge>
          </div>

          <ChartContainer config={chartConfig} className="h-[164px] w-full">
            <BarChart
              data={barData}
              margin={{ top: 8, right: 4, left: 4, bottom: 0 }}
              barCategoryGap="24%"
            >
              <CartesianGrid vertical={false} strokeDasharray="3 3" opacity={0.16} />
              <XAxis
                dataKey="stage"
                tickLine={false}
                axisLine={false}
                tickMargin={8}
                tick={{ fontSize: 11 }}
              />
              <YAxis hide domain={[0, 100]} />
              <ChartTooltip
                cursor={{ fill: "var(--surface-muted)", radius: 6 }}
                content={
                  <ChartTooltipContent
                    formatter={(value) => [`${value}%`, "Readiness"]}
                  />
                }
              />
              <Bar
                dataKey="readiness"
                radius={[4, 4, 0, 0]}
                background={{ fill: "var(--surface-muted)", radius: 4 }}
              >
                {barData.map((entry) => (
                  <Cell
                    key={entry.stage}
                    fill={entry.fill}
                    fillOpacity={entry.readiness === 0 ? 0.3 : 0.92}
                  />
                ))}
              </Bar>
            </BarChart>
          </ChartContainer>
        </div>

        {/* Bottom Circular Progress Rings separated by hairlines */}
        <div className="divide-y divide-border/60 border-t border-border/60 pt-1">
          {metrics.map((m) => (
            <div
              key={m.label}
              className="flex items-center justify-between gap-3 py-2.5 first:pt-2.5 last:pb-0"
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <MiniRing percent={m.pct} color={m.color} />
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-foreground">
                    {m.label}
                  </p>
                  <p className="truncate text-[11px] text-muted-foreground">
                    {m.sub}
                  </p>
                </div>
              </div>
              <Badge
                variant="secondary"
                className="shrink-0 rounded-full font-mono text-[11px] tabular-nums"
              >
                {m.pill}
              </Badge>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
