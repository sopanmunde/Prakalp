"use client";

import * as React from "react";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";
import {
  ArrowUpRight,
  CalendarClock,
  CheckCircle2,
  Clock3,
  Copy,
  FileText,
  FileUp,
  FolderKanban,
  GraduationCap,
  ListTodo,
  Lock,
  MessageSquare,
  Send,
  Target,
  UserCheck,
  Users,
} from "lucide-react";
import { toast } from "sonner";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemSeparator,
  ItemTitle,
} from "@/components/ui/item";
import { Progress } from "@/components/ui/progress";
import { Spinner } from "@/components/ui/spinner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { StudentProposalForm } from "@/components/appform/student-proposal-form";
import { ProposalAnalyticsCard } from "@/components/dashboard/student/proposal-analytics-card";
import { SquircleIcon, type IconTone } from "@/components/dashboard/shared/icon-badge";
import { StudentWelcomeBanner } from "@/components/dashboard/student/student-welcome-banner";
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { ErrorState, LoadingState } from "@/components/dashboard/shared/error-state";
import { AcademicProjectCard } from "@/components/dashboard/shared/academic-project-card";
import { PublicProjectsPanel } from "@/components/dashboard/shared/public-projects-panel";
import { RolePageShell } from "@/components/dashboard/shared/role-page-shell";
import { DashboardStatCard } from "@/components/dashboard/shared/stat-card";
import { StatusBadge } from "@/components/dashboard/shared/status-badge";
import { WireframeCard } from "@/components/dashboard/shared/wireframe-card";
import { WorkflowTimelineCard } from "@/components/dashboard/shared/workflow-timeline-card";
import { GroupsPanel } from "@/components/dashboard/groups-panel";
import {
  MarksPipelinePanel,
  ReviewsSchedulePanel,
} from "@/components/dashboard/services/academic-workflow-panels";
import {
  FeedbackMeetingsPanel,
  MilestonesTasksPanel,
  SubmissionsPanel,
} from "@/components/dashboard/services/student-faculty-panels";
import { ProjectLifecycleStepper } from "@/components/project/lifecycle/stepper";
import {
  Timeline,
  TimelineContent,
  TimelineDate,
  TimelineHeader,
  TimelineIndicator,
  TimelineItem,
  TimelineSeparator,
  TimelineTitle,
} from "@/components/reui/timeline";
import {
  apiFetch,
  workspaceApi,
  type FeedbackDto,
  type GroupDto,
  type MeetingLogDto,
  type MilestoneDto,
  type ProjectDto,
  type ProjectMarksDto,
  type ReviewDto,
  type SubmissionDto,
  type WorkspaceOverviewDto,
} from "@/lib/backend-client";
import { getMenuConfigForPath } from "@/lib/role-menus";

const STUDENT_CFG = getMenuConfigForPath("/dashboard/student", "STUDENT");

function formatDate(value?: string | null) {
  if (!value) return "No date";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "No date";
  return d.toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });
}

function StudentDashboardInner() {
  const searchParams = useSearchParams();
  const activeView = searchParams.get("view") ?? "dashboard";
  const { data: session } = useSession();

  const [overview, setOverview] = useState<WorkspaceOverviewDto | null>(null);
  const [groups, setGroups] = useState<GroupDto[]>([]);
  const [projects, setProjects] = useState<ProjectDto[]>([]);
  const [milestones, setMilestones] = useState<MilestoneDto[]>([]);
  const [submissions, setSubmissions] = useState<SubmissionDto[]>([]);
  const [feedback, setFeedback] = useState<FeedbackDto[]>([]);
  const [meetings, setMeetings] = useState<MeetingLogDto[]>([]);
  const [reviews, setReviews] = useState<ReviewDto[]>([]);
  const [marks, setMarks] = useState<ProjectMarksDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [proposalTitle, setProposalTitle] = useState("");
  const [proposalAbstract, setProposalAbstract] = useState("");
  const [proposalDomain, setProposalDomain] = useState("Software Systems");
  const [savingProposal, setSavingProposal] = useState(false);

  const loadData = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError(null);
    try {
      const [ov, grps, projs, mss, subs, fbs, mtgs, revs, mrks] =
        await Promise.all([
          workspaceApi.overview(),
          apiFetch<GroupDto[]>("/groups?limit=20"),
          apiFetch<ProjectDto[]>("/projects?limit=20"),
          workspaceApi.listMilestones(),
          workspaceApi.listSubmissions(),
          workspaceApi.listFeedback(),
          workspaceApi.listMeetings(),
          workspaceApi.listReviews(),
          workspaceApi.listMarks(),
        ]);
      setOverview(ov);
      setGroups(grps);
      setProjects(projs);
      setMilestones(mss);
      setSubmissions(subs);
      setFeedback(fbs);
      setMeetings(mtgs);
      setReviews(revs);
      setMarks(mrks);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Student workspace.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const userId = session?.user?.id;
  const primaryGroup = groups[0] ?? null;
  const primaryProject = projects[0] ?? null;
  const isGroupLeader = Boolean(
    primaryGroup &&
    (primaryGroup.leader_id === userId ||
      primaryGroup.members.some((m) => m.user_id === userId && m.is_leader))
  );
  const roles = session?.user?.roles ?? ["STUDENT"];

  const lifecycleInfo = useMemo(() => {
    if (marks.some((m) => Boolean(m.published_at))) {
      return { stage: 7, statuses: { 7: "published" } as Record<number, string> };
    }
    if (marks.some((m) => m.locked_by_hod)) {
      return { stage: 6, statuses: { 6: "locked" } as Record<number, string> };
    }
    if (reviews.length > 0 || primaryProject?.status === "REVIEW_SCHEDULED" || primaryProject?.status === "EVALUATED") {
      return { stage: 5, statuses: { 5: "in-progress" } as Record<number, string> };
    }
    if (primaryProject?.status === "APPROVED" || primaryProject?.status === "IN_PROGRESS") {
      return { stage: 4, statuses: { 4: "in-progress" } as Record<number, string> };
    }
    if (primaryProject?.status === "HOD_REVIEW") {
      return { stage: 3, statuses: { 3: "pending-review" } as Record<number, string> };
    }
    if (primaryProject?.status === "SUBMITTED" || primaryProject?.status === "UNDER_GUIDE_REVIEW" || primaryProject?.status === "CHANGES_REQUESTED") {
      return {
        stage: 2,
        statuses: { 2: primaryProject.status === "CHANGES_REQUESTED" ? "changes-requested" : "pending-review" } as Record<number, string>,
      };
    }
    if (primaryGroup) {
      return { stage: 1, statuses: { 1: primaryGroup.status === "APPROVED" ? "approved" : "in-progress" } as Record<number, string> };
    }
    return { stage: 1, statuses: { 1: "not-started" } as Record<number, string> };
  }, [primaryGroup, primaryProject, reviews, marks]);

  const openTasks = useMemo(
    () =>
      milestones.flatMap((m) =>
        m.tasks
          .filter((t) => t.status !== "DONE" && (!t.assigned_to || t.assigned_to === userId))
          .map((t) => ({ ...t, milestoneTitle: m.title }))
      ),
    [milestones, userId]
  );

  const completedTasks = useMemo(() => milestones.flatMap((m) => m.tasks).filter((t) => t.status === "DONE").length, [milestones]);
  const totalTasks = useMemo(() => milestones.flatMap((m) => m.tasks).length, [milestones]);
  const taskProgress = totalTasks > 0 ? Math.round((completedTasks / totalTasks) * 100) : 0;
  const upcomingDeadlines = useMemo(() => {
    const items: { title: string; date: string; kind: string }[] = [];
    milestones.forEach((m) => { if (m.due_date) items.push({ title: m.title, date: m.due_date, kind: "Milestone" }); });
    reviews.forEach((r) => { if (r.scheduled_at) items.push({ title: r.title ?? "Review", date: r.scheduled_at, kind: "Review" }); });
    return items.sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime()).slice(0, 4);
  }, [milestones, reviews]);

  const guideName =
    primaryGroup?.guide_allocations?.find((a) => a.is_primary)?.faculty_name ??
    primaryGroup?.guide_allocations?.[0]?.faculty_name ??
    "Not assigned yet";

  async function handleCreateProposal(e: React.FormEvent) {
    e.preventDefault();
    if (!primaryGroup) {
      toast.error("Create or join a project group first.");
      return;
    }
    setSavingProposal(true);
    try {
      await apiFetch("/projects", {
        method: "POST",
        body: JSON.stringify({
          group_id: primaryGroup.id,
          title: proposalTitle.trim(),
          abstract: proposalAbstract.trim(),
          domain: proposalDomain.trim() || "Software Systems",
        }),
      });
      toast.success("Topic proposal saved as draft.");
      setProposalTitle("");
      setProposalAbstract("");
      await loadData(true);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save proposal.");
    } finally {
      setSavingProposal(false);
    }
  }

  async function handleSubmitProposal(projectId: string) {
    try {
      await apiFetch(`/projects/${projectId}/submit`, { method: "POST" });
      toast.success("Topic proposal submitted to guide.");
      await loadData(true);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to submit proposal.");
    }
  }

  if (loading && !overview) return <LoadingState />;
  if (error) {
    return <ErrorState title="Could not load Student Workspace" description={error} onRetry={() => loadData()} />;
  }

  const quickServices: {
    title: string;
    desc: string;
    href: string;
    icon: typeof Users;
    tone: IconTone;
  }[] = [

      { title: "Topic Proposal", desc: "Draft and submit your idea", href: "/dashboard/student?view=proposal", icon: FileText, tone: "emerald" },
      { title: "Tasks & Milestones", desc: "Track deliverables and progress", href: "/dashboard/student?view=milestones", icon: Target, tone: "violet" },
      { title: "Uploads", desc: "Submit files and versions", href: "/dashboard/student?view=uploads", icon: FileUp, tone: "amber" },
      { title: "Feedback", desc: "Guide comments and meetings", href: "/dashboard/student?view=feedback", icon: MessageSquare, tone: "rose" },
      { title: "Reviews & Marks", desc: "Schedules, scores and grades", href: "/dashboard/student?view=reviews", icon: GraduationCap, tone: "emerald" },
    ];

  return (
    <RolePageShell config={STUDENT_CFG} activeView={activeView} refreshing={refreshing} onRefresh={() => loadData(true)}>
      {activeView === "dashboard" && overview && (
        <div className="space-y-6">
          <StudentWelcomeBanner
            firstName={session?.user?.name?.split(" ")[0]}
            nextStep={overview.student_next_step}
            primaryGroup={primaryGroup}
          />

          <ProjectLifecycleStepper currentStage={lifecycleInfo.stage} stageStatuses={lifecycleInfo.statuses} />

          {primaryGroup && (
            <div className="grid gap-4 xl:grid-cols-12">
              <WorkflowTimelineCard
                group={primaryGroup}
                className={
                  primaryGroup.projects.length > 0
                    ? "xl:col-span-4"
                    : "xl:col-span-12"
                }
              />

              {primaryGroup.projects.length > 0 && (
                <WireframeCard
                  title="Submitted Project Proposals"
                  className="xl:col-span-8"
                  action={<Button size="sm" variant="outline" className="h-7 text-xs" asChild><Link href="/appform">Manage in Wizard</Link></Button>}
                >
                  <div className="grid h-full gap-6 md:grid-cols-12 md:divide-x md:divide-border/80">
                    <div className="flex flex-col md:col-span-7 md:pr-5">
                      {primaryGroup.projects.length === 1 ? (
                        (() => {
                          const p = primaryGroup.projects[0];
                          const initials = primaryGroup.members.map(
                            (m) =>
                              `${m.first_name?.[0] ?? ""}${m.last_name?.[0] ?? ""}`.toUpperCase() ||
                              "ST"
                          );
                          return (
                            <AcademicProjectCard
                              id={p.id}
                              title={p.title}
                              abstract={p.abstract}
                              domain={p.domain}
                              status={p.status}
                              preferenceOrder={p.preference_order}
                              visibility={p.visibility}
                              isSelected={p.is_selected}
                              pdfFileName={p.pdf_file_name}
                              pdfFileSize={p.pdf_file_size}
                              guideComment={p.guide_comment}
                              hodComment={p.hod_comment}
                              deadlineLabel={
                                primaryGroup.edit_deadline
                                  ? new Date(primaryGroup.edit_deadline).toLocaleDateString()
                                  : undefined
                              }
                              memberInitials={initials.length > 0 ? initials : ["ST"]}
                              memberCount={primaryGroup.members.length}
                              commentCount={feedback.length}
                              borderless
                            />
                          );
                        })()
                      ) : (
                        <Tabs defaultValue={primaryGroup.projects[0]?.id} className="flex h-full flex-col gap-4">
                          <TabsList className="w-fit">
                            {primaryGroup.projects.map((p, idx) => (
                              <TabsTrigger key={p.id} value={p.id} className="text-xs">
                                Pref #{p.preference_order ?? idx + 1}
                                {p.is_selected ? " · Selected" : ""}
                              </TabsTrigger>
                            ))}
                          </TabsList>
                          {primaryGroup.projects.map((p) => {
                            const initials = primaryGroup.members.map(
                              (m) =>
                                `${m.first_name?.[0] ?? ""}${m.last_name?.[0] ?? ""}`.toUpperCase() ||
                                "ST"
                            );
                            return (
                              <TabsContent key={p.id} value={p.id} className="mt-0 flex-1">
                                <AcademicProjectCard
                                  id={p.id}
                                  title={p.title}
                                  abstract={p.abstract}
                                  domain={p.domain}
                                  status={p.status}
                                  preferenceOrder={p.preference_order}
                                  visibility={p.visibility}
                                  isSelected={p.is_selected}
                                  pdfFileName={p.pdf_file_name}
                                  pdfFileSize={p.pdf_file_size}
                                  guideComment={p.guide_comment}
                                  hodComment={p.hod_comment}
                                  deadlineLabel={
                                    primaryGroup.edit_deadline
                                      ? new Date(primaryGroup.edit_deadline).toLocaleDateString()
                                      : undefined
                                  }
                                  memberInitials={initials.length > 0 ? initials : ["ST"]}
                                  memberCount={primaryGroup.members.length}
                                  commentCount={feedback.length}
                                  borderless
                                />
                              </TabsContent>
                            );
                          })}
                        </Tabs>
                      )}
                    </div>
                    <div className="border-t border-border/80 pt-5 md:col-span-5 md:border-t-0 md:pt-0 md:pl-2">
                      <ProposalAnalyticsCard
                        group={primaryGroup}
                        taskProgress={taskProgress}
                        completedTasks={completedTasks}
                        totalTasks={totalTasks}
                        borderless
                        workflowPct={
                          primaryGroup.final_decision === "Approved" || primaryGroup.workflow_stage === "Completed"
                            ? 100
                            : primaryGroup.guide_allocations && primaryGroup.guide_allocations.length > 0
                              ? 71
                              : primaryGroup.selected_proposal_id || primaryGroup.projects.some((p) => p.is_selected)
                                ? 57
                                : primaryGroup.submitted_at || primaryGroup.status === "SUBMITTED"
                                  ? 29
                                  : 14
                        }
                      />
                    </div>
                  </div>
                </WireframeCard>
              )}
            </div>
          )}

          <div className="grid gap-4 xl:grid-cols-12">
            <Card className="h-full gap-0 border-border py-0 shadow-xs xl:col-span-8">
              <CardHeader className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 pb-0">
                <div className="min-w-0 space-y-0.5">
                  <CardTitle className="text-base font-semibold tracking-tight">
                    Project Progress
                  </CardTitle>

                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {overview.student_project_status ? (
                    <StatusBadge status={overview.student_project_status} />
                  ) : (
                    <Badge variant="secondary">No status</Badge>
                  )}
                  <Button size="sm" variant="outline" className="h-8 gap-1 text-xs" asChild>
                    <Link href="/dashboard/student?view=milestones">
                      Milestones
                      <ArrowUpRight className="size-3.5" />
                    </Link>
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="flex flex-1 flex-col justify-between gap-6 p-5">
                  <div className="space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-4">
                      <div className="flex min-w-0 items-center gap-4">
                        {/* Circular Radial Progress Ring */}
                        <div className="relative flex size-16 shrink-0 items-center justify-center">
                          <svg className="size-16 -rotate-90" viewBox="0 0 64 64" aria-hidden="true">
                            <circle
                              cx="32"
                              cy="32"
                              r="25"
                              strokeWidth="5"
                              fill="none"
                              className="stroke-muted"
                            />
                            <circle
                              cx="32"
                              cy="32"
                              r="25"
                              strokeWidth="5"
                              fill="none"
                              strokeLinecap="round"
                              strokeDasharray={157.08}
                              strokeDashoffset={157.08 - (157.08 * taskProgress) / 100}
                              style={{ stroke: "var(--chart-1)" }}
                              className="transition-all duration-500"
                            />
                          </svg>
                          <span className="absolute font-mono text-xs font-semibold tabular-nums">
                            {taskProgress}%
                          </span>
                        </div>
                        <div className="min-w-0 space-y-0.5">
                          <p className="truncate text-sm font-semibold sm:text-base">
                            {primaryProject?.title ?? "No project selected yet"}
                          </p>
                          <p className="truncate text-xs text-muted-foreground">
                            {primaryProject?.domain ?? "Choose a domain when creating your proposal"}
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs text-muted-foreground">
                        <span>Task &amp; Milestone Completion</span>
                        <span className="font-mono font-semibold text-foreground tabular-nums">
                          {completedTasks} / {totalTasks} tasks ({taskProgress}%)
                        </span>
                      </div>
                      <Progress value={taskProgress} className="h-2" />
                    </div>
                  </div>

                  {/* Direct on-card summary strip (zero nested boxes) */}
                  <div className="grid gap-4 border-t border-border/60 pt-4 sm:grid-cols-3 sm:divide-x sm:divide-border/60">
                    <div className="flex items-start gap-3">
                      <SquircleIcon icon={UserCheck} tone="emerald" size="sm" />
                      <div className="min-w-0">
                        <p className="text-[11px] text-muted-foreground">Faculty Guide</p>
                        <p className="mt-0.5 truncate text-sm font-medium">{guideName}</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 sm:pl-4">
                      <SquircleIcon icon={Users} tone="blue" size="sm" />
                      <div className="min-w-0">
                        <p className="text-[11px] text-muted-foreground">Project Group</p>
                        <p className="mt-0.5 truncate text-sm font-medium">{primaryGroup?.name ?? "No group yet"}</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 sm:pl-4">
                      <SquircleIcon icon={CalendarClock} tone="amber" size="sm" />
                      <div className="min-w-0">
                        <p className="text-[11px] text-muted-foreground">Next Deadline</p>
                        <p className="mt-0.5 truncate text-sm font-medium">
                          {overview.student_next_deadline ? formatDate(overview.student_next_deadline.due_at) : "No upcoming deadline"}
                        </p>
                      </div>
                    </div>
                  </div>
              </CardContent>
            </Card>

            <WireframeCard
              title="Upcoming Deadlines"
              metric={upcomingDeadlines.length > 0 ? `${upcomingDeadlines.length} scheduled` : undefined}
              className="xl:col-span-4"
            >
              {upcomingDeadlines.length === 0 ? (
                <EmptyState title="No upcoming deadlines" description="Milestone and review dates will appear here." icon={CalendarClock} compact />
              ) : (
                <div className="flex h-full flex-col justify-between gap-4">
                  <div className="divide-y divide-border/60">
                    {upcomingDeadlines.map((item, idx) => {
                      const d = new Date(item.date);
                      const valid = !Number.isNaN(d.getTime());
                      const monthLabel = valid ? d.toLocaleDateString(undefined, { month: "short" }) : "TBD";
                      const dayLabel = valid ? d.toLocaleDateString(undefined, { day: "2-digit" }) : "--";
                      const yearLabel = valid ? String(d.getFullYear()) : "";
                      const isToday = valid && d.toDateString() === new Date().toDateString();

                      return (
                        <div
                          key={`${item.kind}-${item.title}-${idx}`}
                          className="flex items-start gap-3.5 py-3 first:pt-0 last:pb-0"
                        >
                          <div className="flex size-12 shrink-0 flex-col items-center justify-center rounded-xl bg-[var(--chart-4)]/14 leading-none text-[var(--chart-4)]">
                            <span className="text-[10px] font-semibold uppercase tracking-wide">
                              {monthLabel}
                            </span>
                            <span className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                              {dayLabel}
                            </span>
                          </div>
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex items-center justify-between gap-2">
                              <p className="truncate text-sm font-semibold text-foreground">
                                {item.title}
                              </p>
                              {isToday && (
                                <Badge
                                  variant="outline"
                                  className="shrink-0 rounded-full border-[var(--chart-4)]/30 bg-[var(--chart-4)]/12 text-[11px] text-[var(--chart-4)]"
                                >
                                  Today
                                </Badge>
                              )}
                            </div>
                            <p className="text-xs text-muted-foreground">
                              {item.kind}{yearLabel ? ` · ${yearLabel}` : ""}
                            </p>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                  <div className="flex items-center justify-between border-t border-border/60 pt-3 text-xs text-muted-foreground">
                    <span>Synced with review schedule</span>
                    <Link
                      href="/dashboard/student?view=reviews"
                      className="font-medium text-foreground underline-offset-4 hover:underline"
                    >
                      View all →
                    </Link>
                  </div>
                </div>
              )}
            </WireframeCard>
          </div>
        </div>
      )}

      {activeView === "public-projects" && <PublicProjectsPanel />}

      {activeView === "group" && (
        <GroupsPanel groups={groups} mentors={[]} roles={roles} onRefresh={() => loadData(true)} />
      )}

      {activeView === "proposal" && (
        <StudentProposalForm onSubmitted={() => void loadData(true)} />
      )}

      {activeView === "milestones" && (
        <MilestonesTasksPanel milestones={milestones} projects={projects} members={primaryGroup?.members ?? []} mode="student" onRefresh={() => loadData(true)} />
      )}

      {activeView === "uploads" && (
        <SubmissionsPanel submissions={submissions} projects={projects} milestones={milestones} mode="student" isGroupLeader={isGroupLeader} onRefresh={() => loadData(true)} />
      )}

      {activeView === "feedback" && (
        <FeedbackMeetingsPanel feedback={feedback} meetings={meetings} projects={projects} mode="student" onRefresh={() => loadData(true)} />
      )}

      {activeView === "reviews" && (
        <div className="space-y-4">
          <ReviewsSchedulePanel reviews={reviews} projects={projects} mode="student" onRefresh={() => loadData(true)} />
          <MarksPipelinePanel marks={marks} mode="student" onRefresh={() => loadData(true)} />
        </div>
      )}
    </RolePageShell>
  );
}

export default function StudentDashboardPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <StudentDashboardInner />
    </Suspense>
  );
}

