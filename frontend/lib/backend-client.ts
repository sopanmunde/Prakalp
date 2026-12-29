import type { AccountStatus, ProjectStatus, UserRole } from "@/lib/rbac";

export interface UserDto {
  id: string;
  email: string;
  full_name: string;
  status: AccountStatus;
  roles: UserRole[];
  primary_role?: UserRole | null;
  department_id?: string | null;
  department_name?: string | null;
  phone?: string | null;
  is_email_verified?: boolean;
  group_id?: string | null;
  group_name?: string | null;
  created_at: string;
}

export interface GroupMemberDto {
  id: string;
  group_id: string;
  user_id?: string | null;
  first_name: string;
  last_name: string;
  roll_no: string;
  email: string;
  contact: string;
  department_id?: string | null;
  department_name?: string | null;
  class_name?: string | null;
  semester?: string | null;
  section?: string | null;
  is_leader: boolean;
  created_at: string;
}

export interface ProjectDto {
  id: string;
  group_id: string;
  group_name?: string | null;
  department_name?: string | null;
  title: string;
  abstract: string;
  domain?: string | null;
  preference_order?: number;
  visibility?: "PRIVATE" | "PUBLIC";
  is_selected?: boolean;
  pdf_file_name?: string | null;
  pdf_file_size?: number | null;
  pdf_uploaded_at?: string | null;
  duplicate_override_reason?: string | null;
  guide_decision?: string | null;
  guide_comment?: string | null;
  guide_reviewed_at?: string | null;
  hod_decision?: string | null;
  hod_comment?: string | null;
  hod_reviewed_at?: string | null;
  status: ProjectStatus | string;
  guide_approved_by?: string | null;
  hod_approved_by?: string | null;
  created_at: string;
  updated_at: string;
}

export interface GuideAllocationDto {
  id: string;
  group_id: string;
  faculty_id: string;
  faculty_name?: string | null;
  reason?: string | null;
  is_primary: boolean;
  mentor_status?: "PENDING" | "ACCEPTED" | "DECLINED";
  mentor_responded_at?: string | null;
  mentor_response_note?: string | null;
  approved_by_hod: boolean;
  created_at: string;
}

export interface GuidePreferenceDto {
  id: string;
  group_id: string;
  faculty_id: string;
  faculty_name?: string | null;
  faculty_email?: string | null;
  department_name?: string | null;
  preference_order: number;
  created_at: string;
}

export interface WorkflowEventDto {
  id: string;
  group_id: string;
  project_id?: string | null;
  actor_id?: string | null;
  actor_name?: string | null;
  stage: string;
  action: string;
  comment?: string | null;
  created_at: string;
}

export interface GroupDto {
  id: string;
  name: string;
  registration_id?: string | null;
  group_number?: string | null;
  description?: string | null;
  join_code: string;
  department_id?: string | null;
  department_name?: string | null;
  batch_id?: string | null;
  academic_year_id?: string | null;
  project_cycle_id?: string | null;
  class_name?: string | null;
  semester?: string | null;
  section?: string | null;
  status: string;
  workflow_stage?: string;
  final_decision?: string;
  selected_proposal_id?: string | null;
  coordinator_comments?: string | null;
  hod_decision_reason?: string | null;
  submitted_at?: string | null;
  edit_deadline?: string | null;
  max_members: number;
  leader_id: string;
  members: GroupMemberDto[];
  projects: ProjectDto[];
  guide_allocations?: GuideAllocationDto[];
  guide_preferences?: GuidePreferenceDto[];
  workflow_events?: WorkflowEventDto[];
  created_at: string;
}

export interface StatusBreakdownDto { status: string; count: number }
export interface TrendPointDto { period: string; submissions: number; approvals: number }

export interface DashboardSummaryDto {
  role: UserRole | string;
  total_users: number;
  pending_approvals: number;
  total_groups: number;
  total_projects: number;
  submitted_projects: number;
  approved_projects: number;
  approval_rate: number;
  status_breakdown: StatusBreakdownDto[];
  trend: TrendPointDto[];
  recent_projects: ProjectDto[];
  groups: GroupDto[];
  mentors: UserDto[];
}

export interface AuditLogDto {
  id: string;
  actor_id?: string | null;
  action: string;
  target_type: string;
  target_id: string;
  details?: string | null;
  old_value?: Record<string, unknown> | null;
  new_value?: Record<string, unknown> | null;
  created_at: string;
}

let authRedirecting = false;

async function redirectToSignIn(): Promise<void> {
  if (typeof window === "undefined" || authRedirecting) return;
  authRedirecting = true;
  try {
    const { signOut } = await import("next-auth/react");
    await signOut({ redirect: false });
  } catch {}
  window.location.assign("/sign-in");
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const normalized = path.startsWith("/") ? path.slice(1) : path;
  const response = await fetch(`/api/backend/${normalized}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (response.status === 401) {
    await redirectToSignIn();
  }

  if (!response.ok) {
    let message = `Request failed (${response.status}) on /${normalized}`;
    try {
      const raw = await response.text();
      if (raw) {
        try {
          const err = JSON.parse(raw) as { detail?: string };
          if (err.detail) message = err.detail;
        } catch {
          const snippet = raw.replace(/\s+/g, " ").trim().slice(0, 160);
          if (snippet) message = `Request failed (${response.status}) on /${normalized}: ${snippet}`;
        }
      }
    } catch {}
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}


export interface DepartmentDto {
  id: string;
  name: string;
  code: string;
  min_group_size?: number;
  max_group_size?: number;
  created_at?: string;
}
export interface AcademicYearDto { id: string; name: string; is_active: boolean; created_at: string }
export interface BatchDto { id: string; department_id: string; academic_year_id: string; name: string; semester?: string | null; created_at: string }

export async function listDepartments() { return apiFetch<DepartmentDto[]>("/admin/departments?limit=200"); }
export async function createDepartment(payload: { name: string; code: string }) { return apiFetch<DepartmentDto>("/admin/departments", { method: "POST", body: JSON.stringify(payload) }); }
export async function listAcademicYears() { return apiFetch<AcademicYearDto[]>("/admin/academic-years?limit=200"); }
export async function createAcademicYear(payload: { name: string; is_active?: boolean }) { return apiFetch<AcademicYearDto>("/admin/academic-years", { method: "POST", body: JSON.stringify(payload) }); }
export async function listBatches() { return apiFetch<BatchDto[]>("/admin/batches?limit=200"); }
export async function createBatch(payload: { department_id: string; academic_year_id: string; name: string; semester?: string }) { return apiFetch<BatchDto>("/admin/batches", { method: "POST", body: JSON.stringify(payload) }); }
export async function bulkImportUsers(csvText: string) {
  return apiFetch<UserDto[]>("/admin/users/bulk-import", { method: "POST", body: JSON.stringify({ csv_text: csvText }) });
}


export interface NextDeadlineDto {
  title: string;
  due_at: string;
  kind: "MILESTONE" | "REVIEW" | "TASK";
}

export interface DepartmentComparisonDto {
  id: string;
  name: string;
  code: string;
  hod_names: string[];
  total_groups: number;
  total_projects: number;
  overdue_milestones: number;
  locked_results: number;
  published_results: number;
  projects_by_stage: Record<string, number>;
}

export interface WorkspaceOverviewDto {
  user_id: string;
  full_name: string;
  primary_role?: UserRole | null;
  roles: UserRole[];
  department_id?: string | null;
  department_name?: string | null;
  batch_id?: string | null;
  batch_name?: string | null;
  unread_notifications: number;
  user_role_counts: Record<string, number>;
  total_users: number;
  total_departments: number;
  active_batches_count: number;
  active_academic_year?: string | null;
  total_projects: number;
  projects_by_status: Record<string, number>;
  results_awaiting_publish: number;
  marks_to_lock_count: number;
  topics_to_approve_count: number;
  guides_to_approve_count: number;
  overdue_milestones_count: number;
  groups_to_approve_count: number;
  groups_without_guide_count: number;
  upcoming_reviews_count: number;
  pending_review_approvals_count: number;
  faculty_my_groups_count: number;
  faculty_waiting_review_count: number;
  faculty_overdue_milestones_count: number;
  student_project_status?: string | null;
  student_next_step: string;
  student_open_tasks_count: number;
  student_next_deadline?: NextDeadlineDto | null;
  departments_summary: DepartmentComparisonDto[];
}

export interface TaskDto {
  id: string;
  milestone_id: string;
  title: string;
  status: "TODO" | "IN_PROGRESS" | "DONE" | string;
  assigned_to?: string | null;
  assigned_to_name?: string | null;
  due_date?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface MilestoneDto {
  id: string;
  project_id: string;
  project_title: string;
  group_id: string;
  group_name: string;
  title: string;
  description?: string | null;
  due_date?: string | null;
  status: "PENDING" | "SUBMITTED" | "APPROVED" | "RETURNED" | string;
  is_overdue: boolean;
  approved_by?: string | null;
  approved_by_name?: string | null;
  review_notes?: string | null;
  created_at: string;
  tasks: TaskDto[];
}

export interface SubmissionDto {
  id: string;
  project_id: string;
  project_title: string;
  group_id: string;
  group_name: string;
  milestone_id?: string | null;
  milestone_title?: string | null;
  submitted_by: string;
  submitted_by_name?: string | null;
  file_name: string;
  file_path: string;
  version: number;
  status: "SUBMITTED" | "APPROVED" | "RETURNED" | string;
  notes?: string | null;
  created_at: string;
}

export interface FacultyOptionDto {
  id: string;
  full_name: string;
  email: string;
}

export interface CoordinatorBatchDto {
  batch_id: string;
  batch_name: string;
  semester?: string | null;
  academic_year_name: string;
  department_id: string;
  department_name: string;
  coordinator_id?: string | null;
  coordinator_name?: string | null;
  coordinator_email?: string | null;
  eligible_faculty: FacultyOptionDto[];
}

export interface ReviewDto {
  id: string;
  project_id: string;
  project_title: string;
  group_id: string;
  group_name: string;
  department_id?: string | null;
  title?: string | null;
  scheduled_at?: string | null;
  panel?: string | null;
  room?: string | null;
  status: "SCHEDULED" | "COMPLETED" | string;
  approved_by_hod: boolean;
  notes?: string | null;
  created_at: string;
}

export interface RubricTemplateDto {
  id: string;
  department_id?: string | null;
  department_name?: string | null;
  name: string;
  criteria: Record<string, number>;
  max_total: number;
  created_at: string;
}

export interface EvaluationEntryDto {
  id: string;
  review_id: string;
  evaluator_id: string;
  evaluator_name?: string | null;
  rubric_id?: string | null;
  marks: Record<string, number>;
  total: number;
  created_at: string;
}

export interface ProjectMarksDto {
  project_id: string;
  project_title: string;
  group_id: string;
  group_name: string;
  department_id?: string | null;
  department_name?: string | null;
  project_status: string;
  rubric?: RubricTemplateDto | null;
  evaluations: EvaluationEntryDto[];
  total_marks?: number | null;
  grade?: string | null;
  submitted_to_hod: boolean;
  locked_by_hod: boolean;
  remarks?: string | null;
  published_at?: string | null;
  marks_visible: boolean;
}

export interface FeedbackDto {
  id: string;
  project_id: string;
  project_title: string;
  group_name: string;
  author_id: string;
  author_name?: string | null;
  message: string;
  created_at: string;
}

export interface MeetingLogDto {
  id: string;
  project_id: string;
  project_title: string;
  group_id: string;
  group_name: string;
  faculty_id: string;
  faculty_name?: string | null;
  meeting_date: string;
  summary: string;
  action_items?: string | null;
  created_at: string;
}

export interface AnnouncementDto {
  id: string;
  author_id?: string | null;
  author_name?: string | null;
  title: string;
  body: string;
  scope: string;
  department_id?: string | null;
  department_name?: string | null;
  batch_id?: string | null;
  batch_name?: string | null;
  created_at: string;
}

export interface NotificationDto {
  id: string;
  title: string;
  body: string;
  status: "UNREAD" | "READ" | string;
  created_at: string;
}

export interface AnalyticsProjectRowDto {
  project_id: string;
  title: string;
  group_name: string;
  department_name?: string | null;
  status: string;
  total_marks?: number | null;
  grade?: string | null;
  locked_by_hod: boolean;
  published_at?: string | null;
}

export interface AnalyticsDto {
  total_projects: number;
  published_count: number;
  locked_count: number;
  average_marks: number;
  pass_rate: number;
  status_breakdown: Record<string, number>;
  department_metrics: DepartmentComparisonDto[];
  rows: AnalyticsProjectRowDto[];
}

export interface DashboardScopeParams {
  academic_year_id?: string;
  department_id?: string;
  semester?: string;
  class_name?: string;
  batch_id?: string;
}

function _scopeQs(params?: DashboardScopeParams): string {
  const sp = new URLSearchParams();
  if (params?.academic_year_id && params.academic_year_id !== "ALL") sp.set("academic_year_id", params.academic_year_id);
  if (params?.department_id && params.department_id !== "ALL") sp.set("department_id", params.department_id);
  if (params?.semester && params.semester !== "ALL") sp.set("semester", params.semester);
  if (params?.class_name && params.class_name !== "ALL") sp.set("class_name", params.class_name);
  if (params?.batch_id && params.batch_id !== "ALL") sp.set("batch_id", params.batch_id);
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export const workspaceApi = {
  overview: (params?: DashboardScopeParams) =>
    apiFetch<WorkspaceOverviewDto>(`/workspace/overview${_scopeQs(params)}`),
  listMilestones: (projectId?: string) =>
    apiFetch<MilestoneDto[]>(projectId ? `/workspace/milestones?project_id=${projectId}` : "/workspace/milestones"),
  createMilestone: (payload: { project_id: string; title: string; description?: string; due_date?: string }) =>
    apiFetch<MilestoneDto>("/workspace/milestones", { method: "POST", body: JSON.stringify(payload) }),
  updateMilestone: (id: string, payload: { title?: string; description?: string; due_date?: string; status?: string; review_notes?: string }) =>
    apiFetch<MilestoneDto>(`/workspace/milestones/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  createTask: (payload: { milestone_id: string; title: string; assigned_to?: string; due_date?: string; notes?: string }) =>
    apiFetch<TaskDto>("/workspace/tasks", { method: "POST", body: JSON.stringify(payload) }),
  updateTask: (id: string, payload: { title?: string; status?: string; assigned_to?: string; due_date?: string; notes?: string }) =>
    apiFetch<TaskDto>(`/workspace/tasks/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  listSubmissions: (projectId?: string) =>
    apiFetch<SubmissionDto[]>(projectId ? `/workspace/submissions?project_id=${projectId}` : "/workspace/submissions"),
  createSubmission: (payload: { project_id: string; milestone_id?: string; file_name: string; file_path?: string; notes?: string }) =>
    apiFetch<SubmissionDto>("/workspace/submissions", { method: "POST", body: JSON.stringify(payload) }),
  reviewSubmission: (id: string, payload: { status: "APPROVED" | "RETURNED"; notes?: string }) =>
    apiFetch<SubmissionDto>(`/workspace/submissions/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  listCoordinators: () => apiFetch<CoordinatorBatchDto[]>("/workspace/coordinators"),
  assignCoordinator: (payload: { batch_id: string; coordinator_id: string }) =>
    apiFetch<CoordinatorBatchDto>("/workspace/coordinators/assign", { method: "POST", body: JSON.stringify(payload) }),
  listReviews: () => apiFetch<ReviewDto[]>("/workspace/reviews"),
  createReview: (payload: { project_id: string; title: string; scheduled_at: string; panel: string; room: string; notes?: string }) =>
    apiFetch<ReviewDto>("/workspace/reviews", { method: "POST", body: JSON.stringify(payload) }),
  updateReview: (id: string, payload: { title?: string; scheduled_at?: string; panel?: string; room?: string; status?: string; notes?: string }) =>
    apiFetch<ReviewDto>(`/workspace/reviews/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  approveReview: (id: string) => apiFetch<ReviewDto>(`/workspace/reviews/${id}/approve`, { method: "POST", body: JSON.stringify({}) }),
  notifyReview: (id: string) => apiFetch<{ notified: number }>(`/workspace/reviews/${id}/notify`, { method: "POST", body: JSON.stringify({}) }),
  listRubrics: () => apiFetch<RubricTemplateDto[]>("/workspace/rubrics"),
  createRubric: (payload: { department_id?: string | null; name: string; criteria: Record<string, number> }) =>
    apiFetch<RubricTemplateDto>("/workspace/rubrics", { method: "POST", body: JSON.stringify(payload) }),
  updateRubric: (id: string, payload: { department_id?: string | null; name: string; criteria: Record<string, number> }) =>
    apiFetch<RubricTemplateDto>(`/workspace/rubrics/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteRubric: (id: string) => apiFetch<void>(`/workspace/rubrics/${id}`, { method: "DELETE" }),
  listMarks: (params?: DashboardScopeParams) =>
    apiFetch<ProjectMarksDto[]>(`/workspace/marks${_scopeQs(params)}`),
  submitEvaluation: (payload: { project_id: string; review_id?: string | null; rubric_id?: string | null; marks: Record<string, number>; remarks?: string }) =>
    apiFetch<ProjectMarksDto>("/workspace/evaluations", { method: "POST", body: JSON.stringify(payload) }),
  compileMarks: (projectId: string, remarks?: string) =>
    apiFetch<ProjectMarksDto>(`/workspace/marks/${projectId}/compile`, { method: "POST", body: JSON.stringify({ remarks }) }),
  lockMarks: (projectId: string, remarks?: string) =>
    apiFetch<ProjectMarksDto>(`/workspace/marks/${projectId}/lock`, { method: "POST", body: JSON.stringify({ remarks }) }),
  publishMarks: (projectId: string, remarks?: string) =>
    apiFetch<ProjectMarksDto>(`/workspace/marks/${projectId}/publish`, { method: "POST", body: JSON.stringify({ remarks }) }),
  listFeedback: () => apiFetch<FeedbackDto[]>("/workspace/feedback"),
  createFeedback: (payload: { project_id: string; message: string }) =>
    apiFetch<FeedbackDto>("/workspace/feedback", { method: "POST", body: JSON.stringify(payload) }),
  listMeetings: () => apiFetch<MeetingLogDto[]>("/workspace/meetings"),
  createMeeting: (payload: { project_id: string; meeting_date?: string; summary: string; action_items?: string }) =>
    apiFetch<MeetingLogDto>("/workspace/meetings", { method: "POST", body: JSON.stringify(payload) }),
  listAnnouncements: () => apiFetch<AnnouncementDto[]>("/workspace/announcements"),
  createAnnouncement: (payload: { title: string; body: string; scope: string; department_id?: string | null; batch_id?: string | null }) =>
    apiFetch<AnnouncementDto>("/workspace/announcements", { method: "POST", body: JSON.stringify(payload) }),
  listNotifications: () => apiFetch<NotificationDto[]>("/workspace/notifications"),
  markNotificationRead: (id: string) =>
    apiFetch<NotificationDto>(`/workspace/notifications/${id}/read`, { method: "POST", body: JSON.stringify({}) }),
  markAllNotificationsRead: () =>
    apiFetch<{ updated: number }>("/workspace/notifications/read-all", { method: "POST", body: JSON.stringify({}) }),
  analytics: (params?: DashboardScopeParams) =>
    apiFetch<AnalyticsDto>(`/workspace/analytics${_scopeQs(params)}`),
};

export interface EligibleStudentDto {
  user_id: string;
  full_name: string;
  email: string;
  roll_number: string;
  department_id?: string | null;
  department_name?: string | null;
  class_name?: string | null;
  semester?: string | null;
  section?: string | null;
}

export interface FacultyGuideDto {
  id: string;
  full_name: string;
  email: string;
  department_id?: string | null;
  department_name?: string | null;
  assigned_groups_count: number;
  max_groups?: number;
  remaining_capacity?: number;
}

export interface StudentProfileDto {
  user_id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  college_name: string;
  department_id?: string | null;
  department_name?: string | null;
  roll_number: string;
  class_name?: string | null;
  semester?: string | null;
  section?: string | null;
}

export interface ProposalSettingsDto {
  min_proposals: number;
  max_proposals: number;
  max_pdf_size_kb: number;
  edit_window_hours: number;
  college_name: string;
  email_enabled: boolean;
}

export interface ProposalSettingsPublicDto {
  min_proposals: number;
  max_proposals: number;
  max_pdf_size_kb: number;
  edit_window_hours: number;
}

export async function uploadProposalPdf(projectId: string, file: File): Promise<ProjectDto> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`/api/backend/projects/${projectId}/pdf`, {
    method: "POST",
    body: form,
    cache: "no-store",
  });
  if (!res.ok) {
    let message = `Upload failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) message = err.detail;
    } catch {}
    throw new Error(message);
  }
  return (await res.json()) as ProjectDto;
}

export const registrationApi = {
  getProfile: () => apiFetch<StudentProfileDto>("/auth/profile"),
  updateProfile: (payload: Partial<StudentProfileDto>) =>
    apiFetch<StudentProfileDto>("/auth/profile", { method: "PATCH", body: JSON.stringify(payload) }),
  listEligibleStudents: (params?: { q?: string; department_id?: string; class_name?: string; section?: string }) => {
    const sp = new URLSearchParams();
    if (params?.q) sp.set("q", params.q);
    if (params?.department_id) sp.set("department_id", params.department_id);
    if (params?.class_name) sp.set("class_name", params.class_name);
    if (params?.section) sp.set("section", params.section);
    const qs = sp.toString();
    return apiFetch<EligibleStudentDto[]>(`/groups/eligible-students${qs ? `?${qs}` : ""}`);
  },
  listFacultyGuides: (departmentId?: string) =>
    apiFetch<FacultyGuideDto[]>(departmentId ? `/groups/faculty-guides?department_id=${departmentId}` : "/groups/faculty-guides"),
  saveGuidePreferences: (groupId: string, facultyIds: string[]) =>
    apiFetch<GroupDto>(`/groups/${groupId}/guide-preferences`, { method: "PUT", body: JSON.stringify({ faculty_ids: facultyIds }) }),
  submitGroup: (groupId: string) =>
    apiFetch<GroupDto>(`/groups/${groupId}/submit`, { method: "POST", body: JSON.stringify({}) }),
  updateDeadline: (groupId: string, payload: { edit_deadline: string; reopen: boolean; reason: string }) =>
    apiFetch<GroupDto>(`/groups/${groupId}/deadline`, { method: "PATCH", body: JSON.stringify(payload) }),
  selectProposal: (groupId: string, payload: { proposal_id: string; comment?: string }) =>
    apiFetch<GroupDto>(`/groups/${groupId}/select-proposal`, { method: "POST", body: JSON.stringify(payload) }),
  assignGuide: (groupId: string, payload: { faculty_id: string; is_primary?: boolean; reason?: string }) =>
    apiFetch<GroupDto>(`/groups/${groupId}/guide`, { method: "POST", body: JSON.stringify(payload) }),
  respondGuideAllocation: (groupId: string, allocationId: string, payload: { action: "ACCEPT" | "DECLINE"; reason?: string }) =>
    apiFetch<GroupDto>(`/groups/${groupId}/guide/${allocationId}/respond`, { method: "POST", body: JSON.stringify(payload) }),
  hodDecision: (groupId: string, payload: { decision: "APPROVED" | "REJECTED" | "CHANGES_REQUESTED"; reason?: string }) =>
    apiFetch<GroupDto>(`/groups/${groupId}/hod-decision`, { method: "POST", body: JSON.stringify(payload) }),
  listPublicProjects: (params?: { q?: string; department_id?: string }) => {
    const sp = new URLSearchParams();
    if (params?.q) sp.set("q", params.q);
    if (params?.department_id) sp.set("department_id", params.department_id);
    const qs = sp.toString();
    return apiFetch<ProjectDto[]>(`/projects/public${qs ? `?${qs}` : ""}`);
  },
  getSettings: () => apiFetch<ProposalSettingsPublicDto>("/admin/settings/public"),
  getAdminSettings: () => apiFetch<ProposalSettingsDto>("/admin/settings"),
  updateSettings: (payload: Partial<ProposalSettingsDto>) =>
    apiFetch<ProposalSettingsDto>("/admin/settings", { method: "PATCH", body: JSON.stringify(payload) }),
};

export interface UploadErrorDto {
  id: string;
  row_number: number;
  field_name?: string | null;
  error_message: string;
  raw_row?: Record<string, unknown> | null;
}

export interface DuplicateCandidateDto {
  id: string;
  row_number: number;
  existing_user_id?: string | null;
  existing_name?: string | null;
  existing_email?: string | null;
  existing_roll_number?: string | null;
  incoming_data: Record<string, unknown>;
  match_reasons: string[];
  resolution_status: string;
  resolution_note?: string | null;
}

export interface UploadBatchBucketDto {
  department: string;
  class_name: string;
  section: string;
  semester: string;
  students: number;
  faculty: number;
  total: number;
}

export interface UploadBatchSummaryBreakdownDto {
  students: number;
  faculty: number;
  departments: string[];
  classes: string[];
  sections: string[];
  semesters: string[];
  auto_create_departments: string[];
  buckets: UploadBatchBucketDto[];
}

export interface DirectoryUserDto {
  id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  role: string;
  roles: string[];
  status: string;
  department_id?: string | null;
  department_code?: string | null;
  department_name?: string | null;
  roll_number?: string | null;
  erp_id?: string | null;
  class_name?: string | null;
  semester?: string | null;
  section?: string | null;
  designation?: string | null;
  max_groups?: number | null;
  admission_status?: string | null;
  created_at: string;
}

export interface UploadErrorFixPayload {
  full_name?: string;
  email?: string;
  roll_number?: string;
  erp_id?: string;
  department?: string;
  class_name?: string;
  semester?: string;
  section?: string;
  phone?: string;
  role?: string;
  designation?: string;
  max_groups?: number;
  admission_status?: string;
}

export interface DirectoryUserCreatePayload {
  role: "STUDENT" | "MENTOR";
  full_name: string;
  email: string;
  phone?: string;
  department?: string;
  class_name?: string;
  semester?: string;
  section?: string;
  roll_number?: string;
  erp_id?: string;
  designation?: string;
  max_groups?: number;
  admission_status?: string;
}

export interface DirectoryUserUpdatePayload {
  full_name?: string;
  email?: string;
  phone?: string;
  department?: string;
  class_name?: string;
  semester?: string;
  section?: string;
  roll_number?: string;
  erp_id?: string;
  designation?: string;
  max_groups?: number;
  admission_status?: string;
}

export interface BulkErrorActionPayload {
  action: "DELETE_ALL" | "AUTO_TRIM_EMAILS" | "APPLY_DEFAULTS";
  department?: string;
  class_name?: string;
  semester?: string;
  section?: string;
  role?: string;
}

export interface UploadBatchDto {
  id: string;
  import_type: "STUDENT" | "MENTOR" | "FACULTY" | "MIXED";
  file_name: string;
  academic_year_id?: string | null;
  status: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  duplicate_rows: number;
  inserted_rows: number;
  updated_rows: number;
  failed_rows: number;
  created_at: string;
  completed_at?: string | null;
}

export interface UploadBatchDetailDto extends UploadBatchDto {
  preview_rows: Record<string, unknown>[];
  errors: UploadErrorDto[];
  duplicates: DuplicateCandidateDto[];
  summary_breakdown?: UploadBatchSummaryBreakdownDto | null;
}

export interface MarksVisibilityDto {
  id: string;
  department_id?: string | null;
  department_name?: string | null;
  academic_year_id?: string | null;
  is_visible: boolean;
  hod_requested_by?: string | null;
  hod_requested_at?: string | null;
  hod_request_note?: string | null;
  updated_at: string;
}

export interface GuideAutoAssignSuggestionDto {
  group_id: string;
  group_name: string;
  suggested_faculty_id?: string | null;
  suggested_faculty_name?: string | null;
  current_load: number;
  max_groups: number;
  preference_rank?: number | null;
  reason: string;
}

export interface ReviewRoundDto {
  id: string;
  name: string;
  round_number: number;
  department_id?: string | null;
  academic_year_id?: string | null;
  max_marks: number;
  start_date?: string | null;
  end_date?: string | null;
  instructions?: string | null;
  created_at: string;
}

export interface AttendanceDto {
  id: string;
  review_id: string;
  student_id: string;
  student_name?: string | null;
  status: "PRESENT" | "ABSENT";
  remarks?: string | null;
  marked_at: string;
}

export interface PrincipalQueryDto {
  id: string;
  created_by: string;
  created_by_name?: string | null;
  target_user_id?: string | null;
  target_user_name?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  group_id?: string | null;
  subject: string;
  message: string;
  status: string;
  response?: string | null;
  responded_by?: string | null;
  responded_by_name?: string | null;
  responded_at?: string | null;
  created_at: string;
}

export const cpmsApi = {
  previewErpImport: async (formData: FormData): Promise<UploadBatchDetailDto> => {
    const res = await fetch("/api/backend/admin/imports/preview", {
      method: "POST",
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Preview failed" }));
      throw new Error(err.detail || "Preview failed");
    }
    return res.json();
  },
  listImportBatches: () => apiFetch<UploadBatchDto[]>("/admin/imports/batches"),
  getImportBatch: (batchId: string) => apiFetch<UploadBatchDetailDto>(`/admin/imports/batches/${batchId}`),
  deleteImportBatch: (batchId: string) =>
    apiFetch<{ deleted: boolean; id: string; file_name: string }>(`/admin/imports/batches/${batchId}`, {
      method: "DELETE",
    }),
  fixImportError: (batchId: string, errorId: string, payload: UploadErrorFixPayload) =>
    apiFetch<UploadBatchDetailDto>(`/admin/imports/batches/${batchId}/errors/${errorId}/fix`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteImportError: (batchId: string, errorId: string) =>
    apiFetch<UploadBatchDetailDto>(`/admin/imports/batches/${batchId}/errors/${errorId}`, {
      method: "DELETE",
    }),
  bulkActionImportErrors: (batchId: string, payload: BulkErrorActionPayload) =>
    apiFetch<UploadBatchDetailDto>(`/admin/imports/batches/${batchId}/errors/bulk-action`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePreviewRow: (batchId: string, rowNumber: number, payload: UploadErrorFixPayload) =>
    apiFetch<UploadBatchDetailDto>(`/admin/imports/batches/${batchId}/rows/${rowNumber}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deletePreviewRow: (batchId: string, rowNumber: number) =>
    apiFetch<UploadBatchDetailDto>(`/admin/imports/batches/${batchId}/rows/${rowNumber}`, {
      method: "DELETE",
    }),
  resolveDuplicate: (candidateId: string, payload: { action: "MERGE" | "SKIP" | "CREATE_NEW" | "DELETE"; note?: string }) =>
    apiFetch<DuplicateCandidateDto>(`/admin/imports/duplicates/${candidateId}/resolve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  confirmImportBatch: (batchId: string) =>
    apiFetch<UploadBatchDto>(`/admin/imports/batches/${batchId}/confirm`, { method: "POST", body: JSON.stringify({}) }),
  listDirectoryUsers: (params?: { role?: string; department?: string; class_name?: string; section?: string; semester?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.role) qs.set("role", params.role);
    if (params?.department) qs.set("department", params.department);
    if (params?.class_name) qs.set("class_name", params.class_name);
    if (params?.section) qs.set("section", params.section);
    if (params?.semester) qs.set("semester", params.semester);
    if (params?.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<DirectoryUserDto[]>(`/admin/directory${suffix}`);
  },
  deleteUser: (userId: string) =>
    apiFetch<{ deleted: boolean; id: string; email: string }>(`/admin/users/${userId}`, {
      method: "DELETE",
    }),
  createDirectoryUser: (payload: DirectoryUserCreatePayload) =>
    apiFetch<DirectoryUserDto>("/admin/directory", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateDirectoryUser: (userId: string, payload: DirectoryUserUpdatePayload) =>
    apiFetch<DirectoryUserDto>(`/admin/directory/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  bulkDeleteUsers: (userIds: string[]) =>
    apiFetch<{ deleted_count: number; deleted_ids: string[]; skipped: { id: string; reason: string }[] }>("/admin/users/bulk-delete", {
      method: "POST",
      body: JSON.stringify({ user_ids: userIds }),
    }),
  updateFacultyProfile: (userId: string, payload: { faculty_code?: string; designation?: string; employment_status?: string; max_groups: number }) =>
    apiFetch<{ id: string; user_id: string; max_groups: number }>(`/admin/faculty/${userId}/profile`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listMarksVisibility: () => apiFetch<MarksVisibilityDto[]>("/admin/marks-visibility"),
  requestMarksVisibility: (payload: { department_id?: string | null; academic_year_id?: string | null; note: string }) =>
    apiFetch<MarksVisibilityDto>("/admin/marks-visibility/request", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  toggleMarksVisibility: (visibilityId: string, isVisible: boolean) =>
    apiFetch<MarksVisibilityDto>(`/admin/marks-visibility/${visibilityId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_visible: isVisible }),
    }),
  autoAssignSuggest: (groupIds: string[] = []) =>
    apiFetch<GuideAutoAssignSuggestionDto[]>("/groups/auto-assign-suggest", {
      method: "POST",
      body: JSON.stringify({ group_ids: groupIds }),
    }),
  listReviewRounds: () => apiFetch<ReviewRoundDto[]>("/workspace/review-rounds"),
  createReviewRound: (payload: { name: string; round_number: number; max_marks: number; start_date?: string | null; end_date?: string | null; instructions?: string | null }) =>
    apiFetch<ReviewRoundDto>("/workspace/review-rounds", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getReviewAttendance: (reviewId: string) => apiFetch<AttendanceDto[]>(`/workspace/reviews/${reviewId}/attendance`),
  submitReviewAttendance: (reviewId: string, entries: { student_id: string; status: "PRESENT" | "ABSENT"; remarks?: string }[]) =>
    apiFetch<AttendanceDto[]>(`/workspace/reviews/${reviewId}/attendance`, {
      method: "POST",
      body: JSON.stringify({ entries }),
    }),
  listPrincipalQueries: () => apiFetch<PrincipalQueryDto[]>("/workspace/queries"),
  createPrincipalQuery: (payload: { target_user_id?: string | null; department_id?: string | null; group_id?: string | null; subject: string; message: string }) =>
    apiFetch<PrincipalQueryDto>("/workspace/queries", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  respondPrincipalQuery: (queryId: string, response: string) =>
    apiFetch<PrincipalQueryDto>(`/workspace/queries/${queryId}/respond`, {
      method: "POST",
      body: JSON.stringify({ response }),
    }),
  logExport: (payload: { export_type: string; file_format: "CSV" | "PDF" | "EXCEL" | "JSON"; record_count: number }) =>
    apiFetch<{ id: string }>("/workspace/exports/log", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  changePassword: (payload: { current_password: string; new_password: string }) =>
    apiFetch<{ message: string }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  setPassword: (payload: { email: string; token: string; new_password: string }) =>
    apiFetch<{ message: string }>("/auth/set-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  resendSetupLink: (userId: string) =>
    apiFetch<{ sent: boolean; email_dispatched: boolean; dev_token?: string | null }>(`/admin/users/${userId}/resend-setup-link`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  updateDepartmentGroupSize: (deptId: string, payload: { min_group_size: number; max_group_size: number }) =>
    apiFetch<{ id: string; min_group_size: number; max_group_size: number }>(`/admin/departments/${deptId}/group-size`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listDivisions: (batchId?: string) =>
    apiFetch<{ id: string; batch_id: string; name: string; created_at: string }[]>(
      `/admin/divisions${batchId ? `?batch_id=${encodeURIComponent(batchId)}` : ""}`
    ),
  createDivision: (payload: { batch_id: string; name: string }) =>
    apiFetch<{ id: string; batch_id: string; name: string; created_at: string }>("/admin/divisions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listExportLogs: () =>
    apiFetch<{ id: string; user_id: string; export_type: string; file_format: string; record_count: number; created_at: string }[]>(
      "/admin/export-logs"
    ),
  getRetentionSettings: () =>
    apiFetch<{
      marks_retention_years: number;
      audit_log_retention_years: number;
      approved_pdf_retention_years: number;
      unselected_pdf_retention_years: number;
    }>("/admin/retention/settings"),
  updateRetentionSettings: (payload: {
    marks_retention_years: number;
    audit_log_retention_years: number;
    approved_pdf_retention_years: number;
    unselected_pdf_retention_years: number;
  }) =>
    apiFetch<{
      marks_retention_years: number;
      audit_log_retention_years: number;
      approved_pdf_retention_years: number;
      unselected_pdf_retention_years: number;
    }>("/admin/retention/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  previewRetentionCleanup: () =>
    apiFetch<{
      settings: {
        marks_retention_years: number;
        audit_log_retention_years: number;
        approved_pdf_retention_years: number;
        unselected_pdf_retention_years: number;
      };
      total_candidates: number;
      candidates: { item_type: string; item_id: string; label: string; created_at: string; age_days: number }[];
    }>("/admin/retention/preview"),
  executeRetentionCleanup: () =>
    apiFetch<{ deleted_audits: number; deleted_files: number }>("/admin/retention/execute", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  listHodPendingAccounts: () => apiFetch<UserDto[]>("/workspace/hod/pending-accounts"),
  decideHodPendingAccount: (userId: string, payload: { decision: "APPROVE" | "REJECT"; reason?: string }) =>
    apiFetch<UserDto>(`/workspace/hod/accounts/${userId}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  addLateStudent: (payload: {
    full_name: string;
    email: string;
    roll_number: string;
    department_id?: string;
    batch_id?: string;
    semester?: number;
    section?: string;
    phone?: string;
  }) =>
    apiFetch<UserDto>("/workspace/late-student", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  checkOverdueMilestones: () =>
    apiFetch<{ overdue_milestones: number; notifications_sent: number }>("/workspace/milestones/check-overdue", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  listUnassignedStudents: (departmentId?: string) =>
    apiFetch<
      {
        user_id: string;
        full_name: string;
        email: string;
        roll_number: string;
        department_id?: string | null;
        department_name?: string | null;
        class_name?: string | null;
        semester?: number | null;
        section?: string | null;
      }[]
    >(`/groups/unassigned-students${departmentId ? `?department_id=${encodeURIComponent(departmentId)}` : ""}`),
  requestPublicVisibility: (
    projectId: string,
    payload: { action: "PROPOSE" | "GUIDE_APPROVE" | "HOD_APPROVE" | "REJECT"; reason?: string }
  ) =>
    apiFetch<ProjectDto>(`/projects/${projectId}/request-public`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  createConnectRequest: (projectId: string, message: string) =>
    apiFetch<{ id: string; project_id: string; status: string }>(`/projects/${projectId}/connect-requests`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  listMyConnectRequests: () =>
    apiFetch<
      {
        id: string;
        project_id: string;
        project_title: string;
        requester_id: string;
        requester_name: string;
        message: string;
        status: string;
        created_at: string;
        consents: {
          student_id: string;
          student_name: string;
          consented: boolean;
          shared_fields: string[];
          student_email?: string | null;
          student_phone?: string | null;
          consented_at?: string | null;
        }[];
      }[]
    >("/projects/connect-requests/my"),
  submitConnectConsent: (requestId: string, payload: { consented: boolean; shared_fields: string[] }) =>
    apiFetch<{ id: string; status: string }>(`/projects/connect-requests/${requestId}/consent`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
