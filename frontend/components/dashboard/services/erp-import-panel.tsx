"use client";

import * as React from "react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowUpDown,
  CheckCircle2,
  Download,
  FilePlus2,
  FileSpreadsheet,
  GitMerge,
  Layers,
  Pencil,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  UserPlus,
} from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldLabel } from "@/components/ui/field";
import { FilePickerButton } from "@/components/ui/file-picker";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ConfirmationDialog } from "@/components/dashboard/shared/confirmation-dialog";
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { StatusBadge } from "@/components/dashboard/shared/status-badge";
import {
  buildClassOptions,
  buildDepartmentOptions,
  buildSectionOptions,
  buildSemesterOptions,
  ErpDropdownField,
} from "@/components/dashboard/services/erp-attr-selects";
import { ErpAddUserDialog } from "@/components/dashboard/services/erp-add-user-dialog";
import { ErpErrorSolver } from "@/components/dashboard/services/erp-error-solver";
import { ErpDirectoryPanel } from "@/components/dashboard/services/erp-import-directory";
import {
  cpmsApi,
  type AcademicYearDto,
  type BatchDto,
  type DepartmentDto,
  type UploadBatchDetailDto,
  type UploadBatchDto,
  type UploadErrorFixPayload,
} from "@/lib/backend-client";
import { cn } from "@/lib/utils";

const STUDENT_TEMPLATE =
  "full_name,email,roll_number,department,class_name,semester,section,erp_id,phone,admission_status\n" +
  "Aarav Sharma,aarav.cse@prakalp.edu,CSE-2026-101,CSE,Final Year,8,A,ERP-1001,9876543210,REGULAR\n" +
  "Meera Joshi,meera.ece@prakalp.edu,ECE-2026-201,ECE,Third Year,6,B,ERP-1002,9876543211,REGULAR\n" +
  "Rohan Kulkarni,rohan.me@prakalp.edu,ME-2026-301,ME,Final Year,8,A,ERP-1003,9876543212,REGULAR\n" +
  "Sneha Patil,sneha.it@prakalp.edu,IT-2026-401,IT,Second Year,4,C,ERP-1004,9876543213,REGULAR\n";

const DEPT_CLASS_STUDENT_TEMPLATE =
  "full_name,email,roll_number,section,erp_id,phone,admission_status\n" +
  "Aarav Sharma,aarav.batch@prakalp.edu,CSE-2026-501,A,ERP-5001,9876543210,REGULAR\n" +
  "Diya Verma,diya.batch@prakalp.edu,CSE-2026-502,A,ERP-5002,9876543211,REGULAR\n";

const MENTOR_TEMPLATE =
  "full_name,email,erp_id,designation,phone,max_groups\n" +
  "Dr. Priya Nair,priya.nair@prakalp.edu,FAC-201,Associate Professor,9876500001,4\n" +
  "Prof. Rahul Deshmukh,rahul.d@prakalp.edu,FAC-202,Assistant Professor,9876500002,4\n";

function downloadCsv(filename: string, content: string) {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

type UploadMode = "STUDENT_ALL" | "STUDENT_DEPT" | "MENTOR";
type SortPreset = "dept-class" | "class-dept" | "semester" | "name" | "roll";
type PreviewSortKey =
  | "row_number"
  | "full_name"
  | "department"
  | "class_name"
  | "semester"
  | "section"
  | "status";

export function ErpImportWorkflowPanel({
  academicYears = [],
  departments = [],
  batches: orgBatches = [],
  onImported,
}: {
  academicYears?: AcademicYearDto[];
  departments?: DepartmentDto[];
  batches?: BatchDto[];
  onImported?: () => void | Promise<void>;
}) {
  const deptOptions = useMemo(() => buildDepartmentOptions(departments), [departments]);
  const classOptions = useMemo(() => buildClassOptions(orgBatches), [orgBatches]);
  const semesterOptions = useMemo(() => buildSemesterOptions(), []);
  const sectionOptions = useMemo(() => buildSectionOptions(), []);
  const uploadSectionRef = useRef<HTMLDivElement>(null);
  const previewSectionRef = useRef<HTMLDivElement>(null);
  const [uploadMode, setUploadMode] = useState<UploadMode>("STUDENT_ALL");
  const [targetDept, setTargetDept] = useState("");
  const [targetClass, setTargetClass] = useState("");
  const [targetSem, setTargetSem] = useState("");
  const [targetSec, setTargetSec] = useState("");
  const [academicYearId, setAcademicYearId] = useState<string>("NONE");
  const [file, setFile] = useState<File | null>(null);
  const [pickerKey, setPickerKey] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [resolvingId, setResolvingId] = useState<string | null>(null);
  const [batchTab, setBatchTab] = useState<string>("preview");
  const [directoryRefresh, setDirectoryRefresh] = useState(0);
  const [inspectedFromHistory, setInspectedFromHistory] = useState(false);
  const [addUserOpen, setAddUserOpen] = useState(false);
  const [addUserRole, setAddUserRole] = useState<"STUDENT" | "MENTOR">("STUDENT");

  const [activeBatch, setActiveBatch] = useState<UploadBatchDetailDto | null>(null);
  const [batches, setBatches] = useState<UploadBatchDto[]>([]);
  const [deleteBatchTarget, setDeleteBatchTarget] = useState<UploadBatchDto | null>(null);
  const [deletingBatch, setDeletingBatch] = useState(false);

  // Import history pagination
  const [histPage, setHistPage] = useState(1);
  const [histPageSize, setHistPageSize] = useState(10);

  // Row edit & delete state in preview table
  const [editingRow, setEditingRow] = useState<Record<string, unknown> | null>(null);
  const [rowForm, setRowForm] = useState<UploadErrorFixPayload>({});
  const [savingRow, setSavingRow] = useState(false);
  const [deleteRowTarget, setDeleteRowTarget] = useState<Record<string, unknown> | null>(null);
  const [deletingRow, setDeletingRow] = useState(false);

  // Preview table filters & explicit department/class sorting
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [deptFilter, setDeptFilter] = useState("ALL");
  const [classFilter, setClassFilter] = useState("ALL");
  const [semFilter, setSemFilter] = useState("ALL");
  const [secFilter, setSecFilter] = useState("ALL");
  const [sortPreset, setSortPreset] = useState<SortPreset>("dept-class");
  const [sortKey, setSortKey] = useState<PreviewSortKey | null>(null);
  const [sortAsc, setSortAsc] = useState(true);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const resetPreviewFilters = useCallback(() => {
    setSearch("");
    setStatusFilter("ALL");
    setDeptFilter("ALL");
    setClassFilter("ALL");
    setSemFilter("ALL");
    setSecFilter("ALL");
    setSortPreset("dept-class");
    setSortKey(null);
    setSortAsc(true);
    setPage(1);
  }, []);

  const loadBatches = useCallback(async () => {
    try {
      const list = await cpmsApi.listImportBatches();
      setBatches(list);
    } catch {
      // ignore initial permission errors if not admin
    }
  }, []);

  useEffect(() => {
    void loadBatches();
  }, [loadBatches]);

  function resetUploadSlot(focusUpload = false) {
    setFile(null);
    setPickerKey((k) => k + 1);
    if (focusUpload) {
      uploadSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  async function handlePreview(e: React.FormEvent) {
    e.preventDefault();
    if (!file) {
      toast.error("Please select a .csv or .xlsx ERP export file.");
      return;
    }
    if (uploadMode === "STUDENT_DEPT" && (!targetDept.trim() || !targetClass.trim())) {
      toast.error("Please enter both Department and Class for department-specific student upload.");
      return;
    }
    setUploading(true);
    try {
      const form = new FormData();
      const apiType = uploadMode === "MENTOR" ? "MENTOR" : "STUDENT";
      form.append("import_type", apiType);
      if (academicYearId !== "NONE") {
        form.append("academic_year_id", academicYearId);
      }
      if (uploadMode === "STUDENT_DEPT") {
        form.append("target_department", targetDept.trim());
        form.append("target_class_name", targetClass.trim());
        if (targetSem.trim()) form.append("target_semester", targetSem.trim());
        if (targetSec.trim()) form.append("target_section", targetSec.trim());
      }
      form.append("file", file);
      const detail = await cpmsApi.previewErpImport(form);
      setActiveBatch(detail);
      setInspectedFromHistory(false);
      resetPreviewFilters();
      setBatchTab(
        detail.duplicates.length > 0
          ? "duplicates"
          : detail.errors.length > 0
            ? "errors"
            : "preview"
      );
      resetUploadSlot(false);
      toast.success(
        `Preview ready: ${detail.valid_rows} new, ${detail.duplicate_rows} duplicates, ${detail.invalid_rows} errors. Ready to upload another file.`
      );
      await loadBatches();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to parse ERP file.");
    } finally {
      setUploading(false);
    }
  }

  function openEditRow(r: Record<string, unknown>) {
    setEditingRow(r);
    setRowForm({
      full_name: String(r.full_name ?? ""),
      email: String(r.email ?? ""),
      roll_number: String(r.roll_number ?? ""),
      erp_id: String(r.erp_id ?? ""),
      department: String(r.dept_name_raw ?? r.department ?? ""),
      class_name: String(r.class_name ?? ""),
      semester: String(r.semester ?? ""),
      section: String(r.section ?? ""),
      phone: String(r.phone ?? ""),
      role: String(r.role ?? (activeBatch?.import_type === "MENTOR" || activeBatch?.import_type === "FACULTY" ? "MENTOR" : "STUDENT")),
      designation: String(r.designation ?? ""),
    });
  }

  async function handleSavePreviewRow(e: React.FormEvent) {
    e.preventDefault();
    if (!activeBatch || !editingRow) return;
    const rowNumber = Number(editingRow.row_number ?? 0);
    setSavingRow(true);
    try {
      const updated = await cpmsApi.updatePreviewRow(activeBatch.id, rowNumber, rowForm);
      setActiveBatch(updated);
      await loadBatches();
      toast.success(`Updated row #${rowNumber}.`);
      setEditingRow(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update row.");
    } finally {
      setSavingRow(false);
    }
  }

  async function handleDeletePreviewRow() {
    if (!activeBatch || !deleteRowTarget) return;
    const rowNumber = Number(deleteRowTarget.row_number ?? 0);
    setDeletingRow(true);
    try {
      const updated = await cpmsApi.deletePreviewRow(activeBatch.id, rowNumber);
      setActiveBatch(updated);
      await loadBatches();
      toast.success(`Removed row #${rowNumber} from batch.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to remove row.");
    } finally {
      setDeletingRow(false);
      setDeleteRowTarget(null);
    }
  }

  async function handleResolveDuplicate(
    candidateId: string,
    action: "MERGE" | "SKIP" | "CREATE_NEW" | "DELETE"
  ) {
    if (!activeBatch) return;
    setResolvingId(candidateId);
    try {
      await cpmsApi.resolveDuplicate(candidateId, {
        action,
        note: `Resolved by Admin as ${action}`,
      });
      const updated = await cpmsApi.getImportBatch(activeBatch.id);
      setActiveBatch(updated);
      await loadBatches();
      toast.success(
        action === "DELETE"
          ? "Duplicate row removed from batch."
          : `Duplicate marked as ${action}.`
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to resolve duplicate.");
    } finally {
      setResolvingId(null);
    }
  }

  async function handleConfirm() {
    if (!activeBatch) return;
    setConfirming(true);
    try {
      const done = await cpmsApi.confirmImportBatch(activeBatch.id);
      toast.success(
        `Import completed: ${done.inserted_rows} inserted, ${done.updated_rows} updated — now synced to Faculty Preferences, Guide Allocations & Student Groups.`
      );
      const refreshed = await cpmsApi.getImportBatch(activeBatch.id);
      setActiveBatch(refreshed);
      setDirectoryRefresh((n) => n + 1);
      await loadBatches();
      await onImported?.();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to confirm import.");
    } finally {
      setConfirming(false);
    }
  }

  async function handleDeleteHistoryBatch() {
    if (!deleteBatchTarget) return;
    setDeletingBatch(true);
    try {
      await cpmsApi.deleteImportBatch(deleteBatchTarget.id);
      if (activeBatch?.id === deleteBatchTarget.id) {
        setActiveBatch(null);
      }
      toast.success(`Deleted import history "${deleteBatchTarget.file_name}".`);
      await loadBatches();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to delete import batch.");
    } finally {
      setDeletingBatch(false);
      setDeleteBatchTarget(null);
    }
  }

  const pendingDuplicates =
    activeBatch?.duplicates.filter((d) => d.resolution_status === "PENDING") ?? [];

  const breakdown = activeBatch?.summary_breakdown ?? null;
  const previewRows = useMemo(() => activeBatch?.preview_rows ?? [], [activeBatch]);
  const isStudentBatch = (activeBatch?.import_type ?? (uploadMode === "MENTOR" ? "MENTOR" : "STUDENT")) !== "MENTOR" && activeBatch?.import_type !== "FACULTY";
  const isCompleted = activeBatch?.status === "COMPLETED";

  const filterOptions = useMemo(() => {
    const depts = new Set<string>();
    const classes = new Set<string>();
    const sems = new Set<string>();
    const secs = new Set<string>();
    for (const r of previewRows) {
      if (r.status === "REMOVED") continue;
      if (r.department) depts.add(String(r.department));
      if (r.class_name) classes.add(String(r.class_name));
      if (r.semester) sems.add(String(r.semester));
      if (r.section) secs.add(String(r.section));
    }
    return {
      depts: Array.from(depts).sort(),
      classes: Array.from(classes).sort(),
      sems: Array.from(sems).sort(),
      secs: Array.from(secs).sort(),
    };
  }, [previewRows]);

  const filteredPreview = useMemo(() => {
    const ql = search.trim().toLowerCase();
    const list = previewRows.filter((r) => {
      if (statusFilter !== "ALL" && String(r.status ?? "") !== statusFilter) return false;
      if (statusFilter === "ALL" && r.status === "REMOVED") return false;
      if (deptFilter !== "ALL" && String(r.department ?? "") !== deptFilter) return false;
      if (classFilter !== "ALL" && String(r.class_name ?? "") !== classFilter) return false;
      if (semFilter !== "ALL" && String(r.semester ?? "") !== semFilter) return false;
      if (secFilter !== "ALL" && String(r.section ?? "") !== secFilter) return false;
      if (ql) {
        const hay = [
          r.full_name,
          r.email,
          r.department,
          r.class_name,
          r.semester,
          r.section,
          r.roll_number,
          r.erp_id,
          r.designation,
        ]
          .map((x) => String(x ?? ""))
          .join(" ")
          .toLowerCase();
        if (!hay.includes(ql)) return false;
      }
      return true;
    });

    const cmp = (a: unknown, b: unknown) =>
      String(a ?? "ZZZ").toLowerCase().localeCompare(String(b ?? "ZZZ").toLowerCase());

    return list.sort((a, b) => {
      if (sortKey) {
        if (sortKey === "row_number") {
          const diff = Number(a.row_number ?? 0) - Number(b.row_number ?? 0);
          return sortAsc ? diff : -diff;
        }
        const primary = cmp(a[sortKey], b[sortKey]);
        if (primary !== 0) return sortAsc ? primary : -primary;
        return cmp(a.full_name, b.full_name);
      }

      if (sortPreset === "class-dept") {
        return (
          cmp(a.class_name, b.class_name) ||
          cmp(a.department, b.department) ||
          cmp(a.section, b.section) ||
          cmp(a.semester, b.semester) ||
          cmp(a.full_name, b.full_name)
        );
      }
      if (sortPreset === "semester") {
        return (
          cmp(a.semester, b.semester) ||
          cmp(a.department, b.department) ||
          cmp(a.class_name, b.class_name) ||
          cmp(a.section, b.section) ||
          cmp(a.full_name, b.full_name)
        );
      }
      if (sortPreset === "name") {
        return cmp(a.full_name, b.full_name);
      }
      if (sortPreset === "roll") {
        return cmp(a.roll_number || a.erp_id, b.roll_number || b.erp_id);
      }
      // Default: Department -> Class -> Section -> Semester -> Name
      return (
        cmp(a.department, b.department) ||
        cmp(a.class_name, b.class_name) ||
        cmp(a.section, b.section) ||
        cmp(a.semester, b.semester) ||
        cmp(a.full_name, b.full_name)
      );
    });
  }, [previewRows, search, statusFilter, deptFilter, classFilter, semFilter, secFilter, sortPreset, sortKey, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(filteredPreview.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedPreview = filteredPreview.slice(
    (safePage - 1) * pageSize,
    safePage * pageSize
  );

  const histTotalPages = Math.max(1, Math.ceil(batches.length / histPageSize));
  const safeHistPage = Math.min(histPage, histTotalPages);
  const pagedBatches = batches.slice(
    (safeHistPage - 1) * histPageSize,
    safeHistPage * histPageSize
  );

  function toggleSort(key: PreviewSortKey) {
    if (sortKey === key) setSortAsc((v) => !v);
    else {
      setSortKey(key);
      setSortAsc(true);
    }
  }

  return (
    <Tabs defaultValue="import" className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <TabsList>
          <TabsTrigger value="import">Import Studio &amp; History</TabsTrigger>
          <TabsTrigger value="directory">Existing Students &amp; Mentors</TabsTrigger>
        </TabsList>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setAddUserRole("STUDENT");
              setAddUserOpen(true);
            }}
          >
            <UserPlus className="mr-1.5 size-3.5" />
            Add Student
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setAddUserRole("MENTOR");
              setAddUserOpen(true);
            }}
          >
            <UserPlus className="mr-1.5 size-3.5" />
            Add Mentor
          </Button>
          <Badge variant="secondary" className="rounded-full text-xs tabular-nums">
            {batches.length} saved batch{batches.length === 1 ? "" : "es"}
          </Badge>
        </div>
      </div>

      <TabsContent value="import" className="space-y-6">
        {/* 1. Separate Student (All Departments) & Faculty Upload Card */}
        <div ref={uploadSectionRef}>
          <Card className="gap-0 py-0 shadow-xs">
            <CardHeader className="flex flex-wrap items-start justify-between gap-4 px-5 pt-5 pb-0">
              <div className="space-y-0.5">
                <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
                  <FileSpreadsheet className="size-4 text-primary" />
                  ERP Bulk Import — Students &amp; Mentors
                </CardTitle>
                <CardDescription className="text-xs">
                  Upload <strong>Students</strong> (all departments or a specific dept &amp; class) separately from <strong>Mentors</strong>. Mentors can be uploaded without a department—assign Department, Designation, Max Groups, or HOD / Principal role afterward in Existing Students &amp; Mentors. HOD appoints Coordinators; Coordinator assigns Mentors to student groups.
                </CardDescription>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => downloadCsv("erp_students_all_departments.csv", STUDENT_TEMPLATE)}
                >
                  <Download className="mr-1.5 size-3.5" />
                  All Depts Student CSV
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => downloadCsv("erp_students_dept_class.csv", DEPT_CLASS_STUDENT_TEMPLATE)}
                >
                  <Download className="mr-1.5 size-3.5" />
                  Dept/Class Student CSV
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => downloadCsv("erp_mentor_template.csv", MENTOR_TEMPLATE)}
                >
                  <Download className="mr-1.5 size-3.5" />
                  Mentor CSV
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 p-5">
              <form onSubmit={handlePreview} className="space-y-4">
                <div className="grid gap-4 md:grid-cols-2">
                  <Field>
                    <FieldLabel className="text-xs">Upload Mode</FieldLabel>
                    <Select
                      value={uploadMode}
                      onValueChange={(v) => setUploadMode(v as UploadMode)}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="STUDENT_ALL">Students — All Departments</SelectItem>
                        <SelectItem value="STUDENT_DEPT">Students — Specific Dept &amp; Class</SelectItem>
                        <SelectItem value="MENTOR">Mentor Records</SelectItem>
                      </SelectContent>
                    </Select>
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Academic Year</FieldLabel>
                    <Select value={academicYearId} onValueChange={setAcademicYearId}>
                      <SelectTrigger>
                        <SelectValue placeholder="Optional session" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="NONE">Default / Auto</SelectItem>
                        {academicYears.map((y) => (
                          <SelectItem key={y.id} value={y.id}>
                            {y.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </Field>
                </div>

                {uploadMode === "STUDENT_DEPT" && (
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                    <Field>
                      <FieldLabel className="text-xs">Target Department *</FieldLabel>
                      <ErpDropdownField
                        value={targetDept}
                        onChange={setTargetDept}
                        options={deptOptions}
                        placeholder="Departments (All)"
                        noneLabel="Select Department"
                        customPlaceholder="New dept code (e.g. AIML)"
                      />
                    </Field>
                    <Field>
                      <FieldLabel className="text-xs">Target Class *</FieldLabel>
                      <ErpDropdownField
                        value={targetClass}
                        onChange={setTargetClass}
                        options={classOptions}
                        placeholder="Select Class"
                        noneLabel="Select Class"
                        customPlaceholder="e.g. SY BTech"
                      />
                    </Field>
                    <Field>
                      <FieldLabel className="text-xs">Semester (Optional)</FieldLabel>
                      <ErpDropdownField
                        value={targetSem}
                        onChange={setTargetSem}
                        options={semesterOptions}
                        placeholder="All / Auto"
                        noneLabel="None / From CSV"
                        customPlaceholder="e.g. SEM-9"
                      />
                    </Field>
                    <Field>
                      <FieldLabel className="text-xs">Section (Optional)</FieldLabel>
                      <ErpDropdownField
                        value={targetSec}
                        onChange={setTargetSec}
                        options={sectionOptions}
                        placeholder="All / Auto"
                        noneLabel="None / From CSV"
                        customPlaceholder="e.g. G"
                      />
                    </Field>
                  </div>
                )}

                <div className="grid gap-4 border-t border-border/60 pt-4 md:grid-cols-[1fr_220px]">
                  <Field>
                    <FieldLabel className="text-xs">ERP File (.csv / .xlsx)</FieldLabel>
                    <FilePickerButton
                      key={pickerKey}
                      accept=".csv,.xlsx,.xlsm"
                      fileName={file?.name}
                      fileSize={file?.size}
                      onFileSelect={setFile}
                    />
                  </Field>
                  <div className="flex items-end">
                    <Button type="submit" disabled={uploading} className="w-full">
                      <Upload className="mr-1.5 size-4" />
                      {uploading ? "Parsing & Sorting..." : "Upload & Preview"}
                    </Button>
                  </div>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>

        {/* 2. Active Batch Preview & Resolution */}
        {activeBatch && (
          <div ref={previewSectionRef}>
          <Card className="gap-0 py-0 shadow-xs">
            <CardHeader className="flex flex-wrap items-start justify-between gap-4 px-5 pt-5 pb-0">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 gap-1 px-2 text-xs text-muted-foreground hover:text-foreground"
                    onClick={() => {
                      setActiveBatch(null);
                      setInspectedFromHistory(false);
                      uploadSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
                    }}
                  >
                    <ArrowLeft className="size-3.5" />
                    {inspectedFromHistory ? "Back to History" : "Back"}
                  </Button>
                  <CardTitle className="text-base font-semibold tracking-tight">
                    Batch Preview: {activeBatch.file_name}
                  </CardTitle>
                  <Badge variant="outline" className="rounded-full text-[11px]">
                    {activeBatch.import_type === "STUDENT"
                      ? "STUDENTS"
                      : activeBatch.import_type === "MENTOR" || activeBatch.import_type === "FACULTY"
                        ? "MENTOR"
                        : activeBatch.import_type}
                  </Badge>
                  <StatusBadge status={activeBatch.status} />
                </div>
                <CardDescription className="text-xs">
                  Choose department, class, and sort order below — edit or delete any row directly with the action icons.
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => resetUploadSlot(true)}
                >
                  <FilePlus2 className="mr-1.5 size-3.5" />
                  Upload Another File
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                  onClick={() => setDeleteBatchTarget(activeBatch)}
                >
                  <Trash2 className="mr-1.5 size-3.5" />
                  Delete Batch
                </Button>
                {!isCompleted && (
                  <Button
                    type="button"
                    size="sm"
                    disabled={
                      confirming ||
                      pendingDuplicates.length > 0 ||
                      (activeBatch.valid_rows === 0 &&
                        !activeBatch.duplicates.some(
                          (d) =>
                            d.resolution_status === "MERGED" ||
                            d.resolution_status === "CREATED_NEW"
                        ))
                    }
                    onClick={() => void handleConfirm()}
                  >
                    <CheckCircle2 className="mr-1.5 size-4" />
                    {confirming
                      ? "Committing..."
                      : pendingDuplicates.length > 0
                        ? `Resolve ${pendingDuplicates.length} Duplicates`
                        : "Confirm & Commit"}
                  </Button>
                )}
              </div>
            </CardHeader>

            <CardContent className="space-y-5 p-5">
              {/* Inline KPI Strip */}
              <div className="grid grid-cols-2 gap-4 border-t border-b border-border/60 py-3.5 text-xs sm:grid-cols-5">
                <div>
                  <p className="text-muted-foreground">Total Active</p>
                  <p className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                    {activeBatch.total_rows}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Ready (New)</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-[var(--chart-1)] tabular-nums">
                    {activeBatch.valid_rows}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Departments</p>
                  <p className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                    {breakdown?.departments.length ?? 0}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Duplicates</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-[var(--chart-4)] tabular-nums">
                    {activeBatch.duplicate_rows}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Errors</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-destructive tabular-nums">
                    {activeBatch.invalid_rows}
                  </p>
                </div>
              </div>

              {/* Department & Class Grouping Chips */}
              {breakdown && breakdown.buckets.length > 0 && (
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="inline-flex items-center gap-1.5 font-medium text-muted-foreground">
                      <Layers className="size-3.5" />
                      Detected Departments &amp; Classes (click to filter)
                    </span>
                    {breakdown.auto_create_departments.length > 0 && (
                      <span className="text-[11px] text-[var(--chart-2)]">
                        Auto-creates dept: {breakdown.auto_create_departments.join(", ")}
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {breakdown.buckets.map((b) => {
                      const key = `${b.department}|${b.class_name}|${b.section}|${b.semester}`;
                      const isActive =
                        deptFilter === (b.department === "Unassigned" ? "ALL" : b.department) &&
                        classFilter === (b.class_name === "—" ? "ALL" : b.class_name) &&
                        secFilter === (b.section === "—" ? "ALL" : b.section) &&
                        semFilter === (b.semester === "—" ? "ALL" : b.semester) &&
                        !(deptFilter === "ALL" && classFilter === "ALL" && secFilter === "ALL" && semFilter === "ALL");
                      return (
                        <button
                          key={key}
                          type="button"
                          onClick={() => {
                            setDeptFilter(b.department === "Unassigned" ? "ALL" : b.department);
                            setClassFilter(b.class_name === "—" ? "ALL" : b.class_name);
                            setSecFilter(b.section === "—" ? "ALL" : b.section);
                            setSemFilter(b.semester === "—" ? "ALL" : b.semester);
                            setBatchTab("preview");
                            setPage(1);
                          }}
                          className={cn(
                            "rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors tabular-nums outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50",
                            isActive
                              ? "bg-primary text-primary-foreground"
                              : "bg-surface-muted text-foreground hover:bg-accent"
                          )}
                        >
                          {isStudentBatch
                            ? `${b.department} · ${b.class_name} · Sec ${b.section} · ${b.semester} (${b.total})`
                            : `${b.department} (${b.total} faculty)`}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              <Tabs value={batchTab} onValueChange={setBatchTab}>
                <TabsList>
                  <TabsTrigger value="preview">
                    Sorted Data ({previewRows.filter((r) => r.status !== "REMOVED").length})
                  </TabsTrigger>
                  <TabsTrigger value="duplicates">
                    Duplicates ({activeBatch.duplicates.length})
                  </TabsTrigger>
                  <TabsTrigger value="errors">
                    Errors ({activeBatch.invalid_rows})
                  </TabsTrigger>
                </TabsList>

                {/* Preview Table with Department & Class Sorting + Edit/Delete Icons */}
                <TabsContent value="preview" className="mt-4 space-y-4">
                  <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-7">
                    <div className="relative lg:col-span-2">
                      <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
                      <Input
                        value={search}
                        onChange={(e) => {
                          setSearch(e.target.value);
                          setPage(1);
                        }}
                        placeholder="Search name, email, roll, ID..."
                        className="h-8 pl-8 text-xs"
                      />
                    </div>
                    <Select value={deptFilter} onValueChange={(v) => { setDeptFilter(v); setPage(1); }}>
                      <SelectTrigger className="h-8 text-xs"><SelectValue placeholder="Departments (All)" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ALL">Departments (All)</SelectItem>
                        {filterOptions.depts.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}
                      </SelectContent>
                    </Select>
                    <Select value={classFilter} onValueChange={(v) => { setClassFilter(v); setPage(1); }}>
                      <SelectTrigger className="h-8 text-xs"><SelectValue placeholder="Class (All)" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ALL">Class (All)</SelectItem>
                        {filterOptions.classes.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}
                      </SelectContent>
                    </Select>
                    <Select
                      value={sortPreset}
                      onValueChange={(v) => {
                        setSortPreset(v as SortPreset);
                        setSortKey(null);
                        setPage(1);
                      }}
                    >
                      <SelectTrigger className="h-8 text-xs"><SelectValue placeholder="Sort by" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="dept-class">Sort: Dept → Class</SelectItem>
                        <SelectItem value="class-dept">Sort: Class → Dept</SelectItem>
                        <SelectItem value="semester">Sort: Semester</SelectItem>
                        <SelectItem value="name">Sort: Name (A–Z)</SelectItem>
                        <SelectItem value="roll">Sort: Roll / ID</SelectItem>
                      </SelectContent>
                    </Select>
                    <Select value={statusFilter} onValueChange={(v) => { setStatusFilter(v); setPage(1); }}>
                      <SelectTrigger className="h-8 text-xs"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ALL">Active Rows</SelectItem>
                        <SelectItem value="NEW">New Only</SelectItem>
                        <SelectItem value="DUPLICATE">Duplicates</SelectItem>
                        <SelectItem value="INVALID">Invalid</SelectItem>
                        <SelectItem value="REMOVED">Removed</SelectItem>
                      </SelectContent>
                    </Select>
                    <div className="flex gap-2">
                      <Select value={semFilter} onValueChange={(v) => { setSemFilter(v); setPage(1); }}>
                        <SelectTrigger className="h-8 flex-1 text-xs"><SelectValue placeholder="Semester" /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="ALL">Semester (All)</SelectItem>
                          {filterOptions.sems.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                        </SelectContent>
                      </Select>
                      <Select value={secFilter} onValueChange={(v) => { setSecFilter(v); setPage(1); }}>
                        <SelectTrigger className="h-8 flex-1 text-xs"><SelectValue placeholder="Section" /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="ALL">Section (All)</SelectItem>
                          {filterOptions.secs.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-xs text-muted-foreground">
                    <span className="tabular-nums">
                      Showing {pagedPreview.length} of {filteredPreview.length} sorted rows
                    </span>
                    {(deptFilter !== "ALL" || classFilter !== "ALL" || semFilter !== "ALL" || secFilter !== "ALL" || statusFilter !== "ALL" || search || sortPreset !== "dept-class" || sortKey) && (
                      <button
                        type="button"
                        onClick={resetPreviewFilters}
                        className="font-medium text-foreground underline-offset-4 hover:underline"
                      >
                        Reset filters &amp; sort
                      </button>
                    )}
                  </div>

                  <div className="overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead className="w-16">
                            <button type="button" onClick={() => toggleSort("row_number")} className="inline-flex items-center gap-1 hover:text-foreground">
                              Row <ArrowUpDown className="size-3" />
                            </button>
                          </TableHead>
                          <TableHead>
                            <button type="button" onClick={() => toggleSort("status")} className="inline-flex items-center gap-1 hover:text-foreground">
                              Status <ArrowUpDown className="size-3" />
                            </button>
                          </TableHead>
                          <TableHead>
                            <button type="button" onClick={() => toggleSort("full_name")} className="inline-flex items-center gap-1 hover:text-foreground">
                              Name &amp; Email <ArrowUpDown className="size-3" />
                            </button>
                          </TableHead>
                          <TableHead>
                            <button type="button" onClick={() => toggleSort("department")} className="inline-flex items-center gap-1 hover:text-foreground">
                              Department <ArrowUpDown className="size-3" />
                            </button>
                          </TableHead>
                          {isStudentBatch ? (
                            <>
                              <TableHead>
                                <button type="button" onClick={() => toggleSort("class_name")} className="inline-flex items-center gap-1 hover:text-foreground">
                                  Class <ArrowUpDown className="size-3" />
                                </button>
                              </TableHead>
                              <TableHead>
                                <button type="button" onClick={() => toggleSort("semester")} className="inline-flex items-center gap-1 hover:text-foreground">
                                  Sem <ArrowUpDown className="size-3" />
                                </button>
                              </TableHead>
                              <TableHead>
                                <button type="button" onClick={() => toggleSort("section")} className="inline-flex items-center gap-1 hover:text-foreground">
                                  Sec <ArrowUpDown className="size-3" />
                                </button>
                              </TableHead>
                              <TableHead>Roll Number</TableHead>
                            </>
                          ) : (
                            <>
                              <TableHead>Designation</TableHead>
                              <TableHead>Faculty ID</TableHead>
                              <TableHead>Phone</TableHead>
                            </>
                          )}
                          <TableHead className="text-right">Actions</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {pagedPreview.length === 0 ? (
                          <TableRow>
                            <TableCell colSpan={isStudentBatch ? 9 : 8} className="py-8 text-center text-xs text-muted-foreground">
                              No rows match the selected department or class filters.
                            </TableCell>
                          </TableRow>
                        ) : (
                          pagedPreview.map((r, i) => (
                            <TableRow key={`${String(r.row_number)}-${i}`} className="hover:bg-surface-muted/40">
                              <TableCell className="font-mono text-xs tabular-nums">
                                #{String(r.row_number ?? i + 1)}
                              </TableCell>
                              <TableCell>
                                <Badge
                                  variant={
                                    r.status === "NEW"
                                      ? "default"
                                      : r.status === "INVALID"
                                        ? "destructive"
                                        : "secondary"
                                  }
                                  className="rounded-full text-[11px]"
                                >
                                  {String(r.status)}
                                </Badge>
                              </TableCell>
                              <TableCell>
                                <div className="min-w-[160px]">
                                  <p className="text-xs font-semibold text-foreground">
                                    {String(r.full_name || "—")}
                                  </p>
                                  <p className="text-xs text-muted-foreground">
                                    {String(r.email || "—")}
                                  </p>
                                </div>
                              </TableCell>
                              <TableCell className="text-xs font-medium">
                                {String(r.department || "—")}
                                {Boolean(r.auto_create_dept) && (
                                  <span className="ml-1 text-[10px] text-[var(--chart-2)]">(new)</span>
                                )}
                              </TableCell>
                              {isStudentBatch ? (
                                <>
                                  <TableCell className="text-xs text-muted-foreground">
                                    {String(r.class_name || "—")}
                                  </TableCell>
                                  <TableCell className="font-mono text-xs text-muted-foreground tabular-nums">
                                    {String(r.semester || "—")}
                                  </TableCell>
                                  <TableCell className="font-mono text-xs text-muted-foreground">
                                    {String(r.section || "—")}
                                  </TableCell>
                                  <TableCell className="font-mono text-xs tabular-nums">
                                    {String(r.roll_number || "—")}
                                  </TableCell>
                                </>
                              ) : (
                                <>
                                  <TableCell className="text-xs text-muted-foreground">
                                    {String(r.designation || "Assistant Professor")}
                                  </TableCell>
                                  <TableCell className="font-mono text-xs tabular-nums">
                                    {String(r.erp_id || "—")}
                                  </TableCell>
                                  <TableCell className="font-mono text-xs text-muted-foreground tabular-nums">
                                    {String(r.phone || "—")}
                                  </TableCell>
                                </>
                              )}
                              <TableCell className="text-right">
                                <div className="flex items-center justify-end gap-1">
                                  <Button
                                    type="button"
                                    size="icon"
                                    variant="ghost"
                                    title="Edit row"
                                    aria-label={`Edit row ${String(r.row_number)}`}
                                    className="size-7 text-muted-foreground hover:bg-surface-muted hover:text-foreground"
                                    disabled={isCompleted || r.status === "REMOVED"}
                                    onClick={() => openEditRow(r)}
                                  >
                                    <Pencil className="size-3.5" />
                                  </Button>
                                  <Button
                                    type="button"
                                    size="icon"
                                    variant="ghost"
                                    title="Delete row"
                                    aria-label={`Delete row ${String(r.row_number)}`}
                                    className="size-7 text-destructive hover:bg-destructive/10 hover:text-destructive"
                                    disabled={isCompleted || r.status === "REMOVED"}
                                    onClick={() => setDeleteRowTarget(r)}
                                  >
                                    <Trash2 className="size-3.5" />
                                  </Button>
                                </div>
                              </TableCell>
                            </TableRow>
                          ))
                        )}
                      </TableBody>
                    </Table>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/60 pt-3 text-xs">
                    <div className="flex items-center gap-2 text-muted-foreground tabular-nums">
                      <span>
                        Page {safePage} of {totalPages} ({filteredPreview.length} rows)
                      </span>
                      <Select
                        value={String(pageSize)}
                        onValueChange={(v) => {
                          setPageSize(Number(v));
                          setPage(1);
                        }}
                      >
                        <SelectTrigger className="h-7 w-[88px] text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="10">10 / pg</SelectItem>
                          <SelectItem value="25">25 / pg</SelectItem>
                          <SelectItem value="50">50 / pg</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={safePage <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                      >
                        Previous
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={safePage >= totalPages}
                        onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                </TabsContent>

                {/* Duplicates Resolution with Delete Button */}
                <TabsContent value="duplicates" className="mt-4">
                  {activeBatch.duplicates.length === 0 ? (
                    <EmptyState
                      icon={GitMerge}
                      title="No duplicate candidates"
                      description="All valid rows are unique by email, roll/faculty ID, and profile."
                    />
                  ) : (
                    <div className="overflow-x-auto">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead className="w-16">Row</TableHead>
                            <TableHead>Existing Record</TableHead>
                            <TableHead>Incoming Record</TableHead>
                            <TableHead>Match Reason</TableHead>
                            <TableHead>Status</TableHead>
                            <TableHead className="text-right">Actions</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {activeBatch.duplicates.map((dup) => (
                            <TableRow key={dup.id} className="hover:bg-surface-muted/40">
                              <TableCell className="font-mono text-xs tabular-nums">
                                #{dup.row_number}
                              </TableCell>
                              <TableCell>
                                <div className="min-w-[150px] text-xs">
                                  <p className="font-semibold text-foreground">{dup.existing_name ?? "—"}</p>
                                  <p className="text-muted-foreground">{dup.existing_email ?? "—"}</p>
                                  {dup.existing_roll_number && (
                                    <p className="font-mono text-[11px] text-muted-foreground">{dup.existing_roll_number}</p>
                                  )}
                                </div>
                              </TableCell>
                              <TableCell>
                                <div className="min-w-[150px] text-xs">
                                  <p className="font-semibold text-foreground">{String(dup.incoming_data.full_name ?? "—")}</p>
                                  <p className="text-muted-foreground">{String(dup.incoming_data.email ?? "—")}</p>
                                  {Boolean(dup.incoming_data.roll_number || dup.incoming_data.erp_id) && (
                                    <p className="font-mono text-[11px] text-muted-foreground">
                                      {String(dup.incoming_data.roll_number || dup.incoming_data.erp_id)}
                                    </p>
                                  )}
                                </div>
                              </TableCell>
                              <TableCell className="max-w-[200px] text-xs text-muted-foreground">
                                {dup.match_reasons.join(" · ")}
                              </TableCell>
                              <TableCell>
                                <Badge variant="outline" className="rounded-full text-[11px]">
                                  {dup.resolution_status}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-right">
                                <div className="flex flex-wrap justify-end gap-1.5">
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    className="h-7 text-xs"
                                    disabled={resolvingId === dup.id || isCompleted}
                                    onClick={() => void handleResolveDuplicate(dup.id, "MERGE")}
                                  >
                                    Merge
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    className="h-7 text-xs"
                                    disabled={resolvingId === dup.id || isCompleted}
                                    onClick={() => void handleResolveDuplicate(dup.id, "CREATE_NEW")}
                                  >
                                    Create New
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    className="h-7 text-xs"
                                    disabled={resolvingId === dup.id || isCompleted}
                                    onClick={() => void handleResolveDuplicate(dup.id, "SKIP")}
                                  >
                                    Skip
                                  </Button>
                                  <Button
                                    size="icon"
                                    variant="ghost"
                                    title="Delete duplicate row"
                                    aria-label={`Delete duplicate row ${dup.row_number}`}
                                    className="size-7 text-destructive hover:bg-destructive/10 hover:text-destructive"
                                    disabled={resolvingId === dup.id || isCompleted}
                                    onClick={() => void handleResolveDuplicate(dup.id, "DELETE")}
                                  >
                                    <Trash2 className="size-3.5" />
                                  </Button>
                                </div>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  )}
                </TabsContent>

                {/* Error Solver */}
                <TabsContent value="errors" className="mt-4">
                  <ErpErrorSolver
                    batch={activeBatch}
                    departments={departments}
                    batches={orgBatches}
                    onBatchUpdated={async (updated) => {
                      setActiveBatch(updated);
                      await loadBatches();
                    }}
                  />
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>
          </div>
        )}

        {/* 3. Import History Table */}
        <Card className="gap-0 py-0 shadow-xs">
          <CardHeader className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 pb-0">
            <div className="space-y-0.5">
              <CardTitle className="text-base font-semibold tracking-tight">
                Import History
              </CardTitle>
              <CardDescription className="text-xs">
                Inspect previous upload batches or delete specific import history entries individually.
              </CardDescription>
            </div>
            <Button variant="outline" size="sm" onClick={() => void loadBatches()}>
              <RefreshCw className="mr-1.5 size-3.5" />
              Refresh
            </Button>
          </CardHeader>
          <CardContent className="p-5">
            {batches.length === 0 ? (
              <EmptyState
                icon={FileSpreadsheet}
                title="No import batches yet"
                description="Upload a Student (All Departments) or Faculty CSV file above to begin."
              />
            ) : (
              <div>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>File</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Total</TableHead>
                      <TableHead>Inserted</TableHead>
                      <TableHead>Updated</TableHead>
                      <TableHead>Errors</TableHead>
                      <TableHead>Uploaded</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {pagedBatches.map((b) => (
                      <TableRow key={b.id} className="hover:bg-surface-muted/40">
                        <TableCell className="text-xs font-medium">{b.file_name}</TableCell>
                        <TableCell>
                          <Badge variant="outline" className="rounded-full text-[11px]">
                            {b.import_type}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <StatusBadge status={b.status} />
                        </TableCell>
                        <TableCell className="font-mono text-xs tabular-nums">{b.total_rows}</TableCell>
                        <TableCell className="font-mono text-xs tabular-nums">{b.inserted_rows}</TableCell>
                        <TableCell className="font-mono text-xs tabular-nums">{b.updated_rows}</TableCell>
                        <TableCell className="font-mono text-xs tabular-nums">{b.invalid_rows}</TableCell>
                        <TableCell className="font-mono text-xs text-muted-foreground tabular-nums">
                          {new Date(b.created_at).toLocaleDateString()}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <Button
                              size="sm"
                              variant="outline"
                              className="h-7 text-xs"
                              onClick={async () => {
                                const detail = await cpmsApi.getImportBatch(b.id);
                                setActiveBatch(detail);
                                setInspectedFromHistory(true);
                                resetPreviewFilters();
                                setBatchTab("preview");
                                setTimeout(() => {
                                  previewSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
                                }, 50);
                              }}
                            >
                              Inspect
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              title="Delete history batch"
                              aria-label={`Delete import history ${b.file_name}`}
                              className="size-7 text-destructive hover:bg-destructive/10 hover:text-destructive"
                              onClick={() => setDeleteBatchTarget(b)}
                            >
                              <Trash2 className="size-3.5" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              {batches.length > 0 && (
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border/60 pt-3 text-xs">
                  <div className="flex items-center gap-2 text-muted-foreground tabular-nums">
                    <span>
                      Page {safeHistPage} of {histTotalPages} ({batches.length} batches)
                    </span>
                    <Select
                      value={String(histPageSize)}
                      onValueChange={(v) => {
                        setHistPageSize(Number(v));
                        setHistPage(1);
                      }}
                    >
                      <SelectTrigger className="h-7 w-[88px] text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="10">10 / pg</SelectItem>
                        <SelectItem value="25">25 / pg</SelectItem>
                        <SelectItem value="50">50 / pg</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={safeHistPage <= 1}
                      onClick={() => setHistPage((p) => Math.max(1, p - 1))}
                    >
                      Previous
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={safeHistPage >= histTotalPages}
                      onClick={() => setHistPage((p) => Math.min(histTotalPages, p + 1))}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </div>
            )}
          </CardContent>
        </Card>
      </TabsContent>

      {/* 4. Existing Students & Faculty Directory */}
      <TabsContent value="directory">
        <ErpDirectoryPanel
          refreshSignal={directoryRefresh}
          departments={departments}
          batches={orgBatches}
          onChanged={onImported}
        />
      </TabsContent>

      {/* Edit Preview Row Dialog */}
      <Dialog open={Boolean(editingRow)} onOpenChange={(open) => !open && setEditingRow(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-base">
              Edit Row #{String(editingRow?.row_number ?? "")}
            </DialogTitle>
            <DialogDescription className="text-xs">
              Update details and re-validate. Changes are automatically re-sorted by department and class.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSavePreviewRow} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field>
                <FieldLabel className="text-xs">Full Name *</FieldLabel>
                <Input
                  value={rowForm.full_name ?? ""}
                  onChange={(e) => setRowForm((f) => ({ ...f, full_name: e.target.value }))}
                  required
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Email *</FieldLabel>
                <Input
                  type="email"
                  value={rowForm.email ?? ""}
                  onChange={(e) => setRowForm((f) => ({ ...f, email: e.target.value }))}
                  required
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Department</FieldLabel>
                <ErpDropdownField
                  value={rowForm.department ?? ""}
                  onChange={(v) => setRowForm((f) => ({ ...f, department: v }))}
                  options={deptOptions}
                  placeholder="Select department"
                  noneLabel="Select department"
                />
              </Field>
              {isStudentBatch ? (
                <>
                  <Field>
                    <FieldLabel className="text-xs">Roll Number *</FieldLabel>
                    <Input
                      value={rowForm.roll_number ?? ""}
                      onChange={(e) => setRowForm((f) => ({ ...f, roll_number: e.target.value }))}
                      placeholder="e.g. CSE-2026-101"
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Class</FieldLabel>
                    <ErpDropdownField
                      value={rowForm.class_name ?? ""}
                      onChange={(v) => setRowForm((f) => ({ ...f, class_name: v }))}
                      options={classOptions}
                      placeholder="Select class"
                      noneLabel="Select class"
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Semester</FieldLabel>
                    <ErpDropdownField
                      value={rowForm.semester ?? ""}
                      onChange={(v) => setRowForm((f) => ({ ...f, semester: v }))}
                      options={semesterOptions}
                      placeholder="Select semester"
                      noneLabel="Select semester"
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Section</FieldLabel>
                    <ErpDropdownField
                      value={rowForm.section ?? ""}
                      onChange={(v) => setRowForm((f) => ({ ...f, section: v }))}
                      options={sectionOptions}
                      placeholder="Select section"
                      noneLabel="Select section"
                    />
                  </Field>
                </>
              ) : (
                <>
                  <Field>
                    <FieldLabel className="text-xs">Faculty / ERP ID</FieldLabel>
                    <Input
                      value={rowForm.erp_id ?? ""}
                      onChange={(e) => setRowForm((f) => ({ ...f, erp_id: e.target.value }))}
                      placeholder="e.g. FAC-201"
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Designation</FieldLabel>
                    <Input
                      value={rowForm.designation ?? ""}
                      onChange={(e) => setRowForm((f) => ({ ...f, designation: e.target.value }))}
                      placeholder="e.g. Assistant Professor"
                    />
                  </Field>
                </>
              )}
              <Field>
                <FieldLabel className="text-xs">Phone</FieldLabel>
                <Input
                  value={rowForm.phone ?? ""}
                  onChange={(e) => setRowForm((f) => ({ ...f, phone: e.target.value }))}
                  placeholder="Optional phone"
                />
              </Field>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setEditingRow(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={savingRow}>
                {savingRow ? "Saving..." : "Save Changes"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmationDialog
        open={Boolean(deleteRowTarget)}
        onOpenChange={(open) => !open && setDeleteRowTarget(null)}
        title={`Delete row #${String(deleteRowTarget?.row_number ?? "")}?`}
        description={`This removes "${String(deleteRowTarget?.full_name ?? "this row")}" from the current import batch before committing.`}
        confirmLabel="Delete Row"
        destructive
        loading={deletingRow}
        onConfirm={handleDeletePreviewRow}
      />

      <ErpAddUserDialog
        open={addUserOpen}
        initialRole={addUserRole}
        departments={departments}
        batches={orgBatches}
        onOpenChange={setAddUserOpen}
        onCreated={async () => {
          setDirectoryRefresh((n) => n + 1);
          await onImported?.();
        }}
      />

      <ConfirmationDialog
        open={Boolean(deleteBatchTarget)}
        onOpenChange={(open) => !open && setDeleteBatchTarget(null)}
        title="Delete import history batch?"
        description={`This deletes "${deleteBatchTarget?.file_name}" along with its preview, error logs, and duplicate candidates. Already-committed users in the database are not deleted.`}
        confirmLabel="Delete Batch"
        destructive
        loading={deletingBatch}
        onConfirm={handleDeleteHistoryBatch}
      />
    </Tabs>
  );
}
