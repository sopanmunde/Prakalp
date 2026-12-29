"use client";

import * as React from "react";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowUpDown,
  Layers,
  Pencil,
  RefreshCw,
  Search,
  Trash2,
  UserPlus,
  Users,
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
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldLabel } from "@/components/ui/field";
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
import {
  apiFetch,
  cpmsApi,
  type BatchDto,
  type DepartmentDto,
  type DirectoryUserDto,
  type DirectoryUserUpdatePayload,
} from "@/lib/backend-client";

interface ErpDirectoryPanelProps {
  refreshSignal?: number;
  departments?: DepartmentDto[];
  batches?: BatchDto[];
  onChanged?: () => void | Promise<void>;
}

type SortPreset = "dept-class" | "class-dept" | "semester" | "name" | "roll";
type SortKey = "full_name" | "role" | "department_code" | "semester" | "class_name" | "section";

export function ErpDirectoryPanel({
  refreshSignal = 0,
  departments = [],
  batches = [],
  onChanged,
}: ErpDirectoryPanelProps) {
  const deptOptions = useMemo(() => buildDepartmentOptions(departments), [departments]);
  const classOptions = useMemo(() => buildClassOptions(batches), [batches]);
  const semesterOptions = useMemo(() => buildSemesterOptions(), []);
  const sectionOptions = useMemo(() => buildSectionOptions(), []);
  const [users, setUsers] = useState<DirectoryUserDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [roleFilter, setRoleFilter] = useState("STUDENT");
  const [deptFilter, setDeptFilter] = useState("ALL");
  const [classFilter, setClassFilter] = useState("ALL");
  const [semFilter, setSemFilter] = useState("ALL");
  const [secFilter, setSecFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [sortPreset, setSortPreset] = useState<SortPreset>("dept-class");
  const [sortKey, setSortKey] = useState<SortKey | null>(null);
  const [sortAsc, setSortAsc] = useState(true);

  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [deleteTarget, setDeleteTarget] = useState<DirectoryUserDto | null>(null);
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false);

  const [editTarget, setEditTarget] = useState<DirectoryUserDto | null>(null);
  const [editForm, setEditForm] = useState<DirectoryUserUpdatePayload>({});
  const [editRoleChoice, setEditRoleChoice] = useState<"KEEP" | "PRINCIPAL" | "HOD">("KEEP");
  const [savingEdit, setSavingEdit] = useState(false);

  const [addOpen, setAddOpen] = useState(false);
  const [addRole, setAddRole] = useState<"STUDENT" | "MENTOR">("STUDENT");

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const activePrincipal = useMemo(
    () =>
      users.find(
        (u) => u.status === "ACTIVE" && u.roles.includes("PRINCIPAL")
      ) ?? null,
    [users]
  );

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    try {
      const data = await cpmsApi.listDirectoryUsers();
      setUsers(data);
      setSelectedIds(new Set());
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Failed to load directory users."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDirectory();
  }, [loadDirectory, refreshSignal]);

  const options = useMemo(() => {
    const depts = new Set<string>();
    const classes = new Set<string>();
    const sems = new Set<string>();
    const secs = new Set<string>();
    const bucketMap = new Map<string, { dept: string; className: string; count: number }>();
    for (const u of users) {
      if (roleFilter === "STUDENT" && !u.roles.includes("STUDENT")) continue;
      if (roleFilter === "MENTOR" && !u.roles.some((r) => ["MENTOR", "HOD", "COORDINATOR"].includes(r))) continue;
      if (u.department_code) depts.add(u.department_code);
      if (u.class_name) classes.add(u.class_name);
      if (u.semester) sems.add(u.semester);
      if (u.section) secs.add(u.section);
      const d = u.department_code ?? "Unassigned";
      const c = u.roles.includes("STUDENT") ? (u.class_name ?? "General") : "Faculty";
      const k = `${d}|${c}`;
      const existing = bucketMap.get(k);
      if (existing) existing.count += 1;
      else bucketMap.set(k, { dept: d, className: c, count: 1 });
    }
    const buckets = Array.from(bucketMap.values()).sort(
      (a, b) => a.dept.localeCompare(b.dept) || a.className.localeCompare(b.className)
    );
    return {
      depts: Array.from(depts).sort(),
      classes: Array.from(classes).sort(),
      sems: Array.from(sems).sort(),
      secs: Array.from(secs).sort(),
      buckets,
    };
  }, [users, roleFilter]);

  const filteredUsers = useMemo(() => {
    const ql = search.trim().toLowerCase();
    const list = users.filter((u) => {
      if (roleFilter === "STUDENT" && !u.roles.includes("STUDENT")) return false;
      if (
        roleFilter === "MENTOR" &&
        !u.roles.some((r) => ["MENTOR", "HOD", "COORDINATOR"].includes(r))
      ) {
        return false;
      }
      if (deptFilter === "UNASSIGNED") {
        if (u.department_code) return false;
      } else if (deptFilter !== "ALL" && (u.department_code ?? "") !== deptFilter) {
        return false;
      }
      if (classFilter !== "ALL" && (u.class_name ?? "") !== classFilter) return false;
      if (semFilter !== "ALL" && (u.semester ?? "") !== semFilter) return false;
      if (secFilter !== "ALL" && (u.section ?? "") !== secFilter) return false;
      if (ql) {
        const hay = [
          u.full_name,
          u.email,
          u.roll_number ?? "",
          u.erp_id ?? "",
          u.department_code ?? "",
          u.class_name ?? "",
          u.semester ?? "",
          u.section ?? "",
          u.designation ?? "",
        ]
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
        const diff = cmp(a[sortKey], b[sortKey]);
        if (diff !== 0) return sortAsc ? diff : -diff;
        return a.full_name.localeCompare(b.full_name);
      }
      if (sortPreset === "class-dept") {
        return (
          cmp(a.class_name, b.class_name) ||
          cmp(a.department_code, b.department_code) ||
          cmp(a.section, b.section) ||
          cmp(a.semester, b.semester) ||
          cmp(a.full_name, b.full_name)
        );
      }
      if (sortPreset === "semester") {
        return (
          cmp(a.semester, b.semester) ||
          cmp(a.department_code, b.department_code) ||
          cmp(a.class_name, b.class_name) ||
          cmp(a.full_name, b.full_name)
        );
      }
      if (sortPreset === "name") return cmp(a.full_name, b.full_name);
      if (sortPreset === "roll") {
        return cmp(a.roll_number || a.erp_id, b.roll_number || b.erp_id);
      }
      return (
        cmp(a.department_code, b.department_code) ||
        cmp(a.class_name, b.class_name) ||
        cmp(a.section, b.section) ||
        cmp(a.semester, b.semester) ||
        cmp(a.full_name, b.full_name)
      );
    });
  }, [users, roleFilter, deptFilter, classFilter, semFilter, secFilter, search, sortPreset, sortKey, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(filteredUsers.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedUsers = filteredUsers.slice((safePage - 1) * pageSize, safePage * pageSize);

  const deletableVisible = pagedUsers.filter((u) => !u.roles.includes("ADMIN"));
  const allVisibleSelected =
    deletableVisible.length > 0 &&
    deletableVisible.every((u) => selectedIds.has(u.id));

  function toggleSort(key: SortKey) {
    if (sortKey === key) setSortAsc((v) => !v);
    else {
      setSortKey(key);
      setSortAsc(true);
    }
  }

  function toggleAllVisible(checked: boolean) {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      for (const u of deletableVisible) {
        if (checked) next.add(u.id);
        else next.delete(u.id);
      }
      return next;
    });
  }

  function toggleOne(id: string, checked: boolean) {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  function openEdit(u: DirectoryUserDto) {
    setEditTarget(u);
    setEditRoleChoice("KEEP");
    setEditForm({
      full_name: u.full_name,
      email: u.email,
      phone: u.phone ?? "",
      department: u.department_code ?? u.department_name ?? "",
      class_name: u.class_name ?? "",
      semester: u.semester ?? "",
      section: u.section ?? "",
      roll_number: u.roll_number ?? "",
      erp_id: u.erp_id ?? "",
      designation: u.designation ?? "",
      max_groups: u.max_groups ?? 4,
    });
  }

  async function handleSaveEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!editTarget) return;
    setSavingEdit(true);
    try {
      const updated = await cpmsApi.updateDirectoryUser(editTarget.id, editForm);
      if (editRoleChoice !== "KEEP") {
        await apiFetch(`/admin/users/${editTarget.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            role: editRoleChoice,
            department_id: updated.department_id ?? undefined,
            is_primary: true,
          }),
        });
      }
      toast.success(
        editRoleChoice !== "KEEP"
          ? `Updated ${updated.full_name} and assigned role ${editRoleChoice}.`
          : `Updated ${editForm.full_name ?? editTarget.full_name}.`
      );
      setEditTarget(null);
      await loadDirectory();
      await onChanged?.();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update record.");
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleSingleDelete() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await cpmsApi.deleteUser(deleteTarget.id);
      toast.success(`Removed ${deleteTarget.full_name} from the database.`);
      await loadDirectory();
      await onChanged?.();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to remove user.");
    } finally {
      setBusy(false);
      setDeleteTarget(null);
    }
  }

  async function handleBulkDelete() {
    const ids = Array.from(selectedIds);
    if (!ids.length) return;
    setBusy(true);
    try {
      const res = await cpmsApi.bulkDeleteUsers(ids);
      toast.success(
        `Removed ${res.deleted_count} account(s)${res.skipped.length ? ` (${res.skipped.length} skipped)` : ""}.`
      );
      await loadDirectory();
      await onChanged?.();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Bulk delete failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="gap-0 py-0 shadow-xs">
      <CardHeader className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 pb-0">
        <div className="min-w-0 space-y-0.5">
          <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
            <Users className="size-4 text-primary" />
            Existing Students &amp; Mentors Directory
          </CardTitle>
          <CardDescription className="text-xs">
            Choose a department and class to sort and manage records — use the edit and delete icons on each row to update or remove accounts.
          </CardDescription>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setAddRole("STUDENT");
              setAddOpen(true);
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
              setAddRole("MENTOR");
              setAddOpen(true);
            }}
          >
            <UserPlus className="mr-1.5 size-3.5" />
            Add Mentor
          </Button>
          {selectedIds.size > 0 && (
            <Button
              type="button"
              variant="destructive"
              size="sm"
              disabled={busy}
              onClick={() => setBulkDeleteOpen(true)}
            >
              <Trash2 className="mr-1.5 size-3.5" />
              Remove Selected ({selectedIds.size})
            </Button>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={loading}
            onClick={() => void loadDirectory()}
          >
            <RefreshCw className="mr-1.5 size-3.5" />
            Refresh
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-4 p-5">
        {/* Search, Department/Class Filters & Explicit Sort Preset */}
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-7">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, email, roll, ID..."
              className="h-8 pl-8 text-xs"
            />
          </div>
          <Select value={roleFilter} onValueChange={setRoleFilter}>
            <SelectTrigger className="h-8 text-xs">
              <SelectValue placeholder="Role" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="STUDENT">Students (All Depts)</SelectItem>
              <SelectItem value="MENTOR">Mentor Records</SelectItem>
              <SelectItem value="ALL">All Accounts</SelectItem>
            </SelectContent>
          </Select>
          <Select value={deptFilter} onValueChange={setDeptFilter}>
            <SelectTrigger className="h-8 text-xs">
              <SelectValue placeholder="Departments (All)" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">Departments (All)</SelectItem>
              <SelectItem value="UNASSIGNED">Unassigned Dept</SelectItem>
              {options.depts.map((d) => (
                <SelectItem key={d} value={d}>{d}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={classFilter} onValueChange={setClassFilter}>
            <SelectTrigger className="h-8 text-xs">
              <SelectValue placeholder="Class (All)" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">Class (All)</SelectItem>
              {options.classes.map((c) => (
                <SelectItem key={c} value={c}>{c}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select
            value={sortPreset}
            onValueChange={(v) => {
              setSortPreset(v as SortPreset);
              setSortKey(null);
            }}
          >
            <SelectTrigger className="h-8 text-xs">
              <SelectValue placeholder="Sort by" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="dept-class">Sort: Dept → Class</SelectItem>
              <SelectItem value="class-dept">Sort: Class → Dept</SelectItem>
              <SelectItem value="semester">Sort: Semester</SelectItem>
              <SelectItem value="name">Sort: Name (A–Z)</SelectItem>
              <SelectItem value="roll">Sort: Roll / ID</SelectItem>
            </SelectContent>
          </Select>
          <div className="flex gap-2">
            <Select value={semFilter} onValueChange={setSemFilter}>
              <SelectTrigger className="h-8 flex-1 text-xs">
                <SelectValue placeholder="Semester" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">Semester (All)</SelectItem>
                {options.sems.map((s) => (
                  <SelectItem key={s} value={s}>{s}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={secFilter} onValueChange={setSecFilter}>
              <SelectTrigger className="h-8 flex-1 text-xs">
                <SelectValue placeholder="Section" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">Section (All)</SelectItem>
                {options.secs.map((s) => (
                  <SelectItem key={s} value={s}>{s}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* Department-wise & Class-wise Summary Chips */}
        {options.buckets.length > 0 && (
          <div className="space-y-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
              <Layers className="size-3.5" />
              Department &amp; Class Overview (click to filter)
            </span>
            <div className="flex flex-wrap gap-1.5">
              {options.buckets.map((b) => {
                const isActive =
                  deptFilter === (b.dept === "Unassigned" ? "ALL" : b.dept) &&
                  (b.className === "Faculty" || b.className === "General"
                    ? classFilter === "ALL"
                    : classFilter === b.className);
                return (
                  <button
                    key={`${b.dept}|${b.className}`}
                    type="button"
                    onClick={() => {
                      setDeptFilter(b.dept === "Unassigned" ? "UNASSIGNED" : b.dept);
                      setClassFilter(
                        b.className === "Faculty" || b.className === "General"
                          ? "ALL"
                          : b.className
                      );
                      setPage(1);
                    }}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors tabular-nums outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 ${
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "bg-surface-muted text-foreground hover:bg-accent"
                    }`}
                  >
                    {b.dept} · {b.className} ({b.count})
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span className="tabular-nums">
            Showing {pagedUsers.length} of {filteredUsers.length} matching ({users.length} total)
          </span>
          {(deptFilter !== "ALL" || classFilter !== "ALL" || semFilter !== "ALL" || secFilter !== "ALL" || roleFilter !== "STUDENT" || search || sortPreset !== "dept-class" || sortKey) && (
            <button
              type="button"
              onClick={() => {
                setRoleFilter("STUDENT");
                setDeptFilter("ALL");
                setClassFilter("ALL");
                setSemFilter("ALL");
                setSecFilter("ALL");
                setSearch("");
                setSortPreset("dept-class");
                setSortKey(null);
                setPage(1);
              }}
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              Reset filters &amp; sort
            </button>
          )}
        </div>

        {loading ? (
          <p className="py-8 text-center text-xs text-muted-foreground">
            Loading existing students and faculty...
          </p>
        ) : filteredUsers.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No matching records"
            description="Adjust department/class filters or import records first."
          />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10">
                    <Checkbox
                      checked={allVisibleSelected}
                      aria-label="Select all deletable records"
                      onCheckedChange={(v) => toggleAllVisible(Boolean(v))}
                    />
                  </TableHead>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort("full_name")}
                      className="inline-flex items-center gap-1 hover:text-foreground"
                    >
                      Name &amp; Email <ArrowUpDown className="size-3" />
                    </button>
                  </TableHead>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort("department_code")}
                      className="inline-flex items-center gap-1 hover:text-foreground"
                    >
                      Dept <ArrowUpDown className="size-3" />
                    </button>
                  </TableHead>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort("class_name")}
                      className="inline-flex items-center gap-1 hover:text-foreground"
                    >
                      Class / Sem / Sec <ArrowUpDown className="size-3" />
                    </button>
                  </TableHead>
                  <TableHead>Roll / ERP ID</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {pagedUsers.map((u) => {
                  const isAdmin = u.roles.includes("ADMIN");
                  const isStudent = u.roles.includes("STUDENT");
                  return (
                    <TableRow key={u.id} className="hover:bg-surface-muted/40">
                      <TableCell>
                        <Checkbox
                          disabled={isAdmin}
                          checked={selectedIds.has(u.id)}
                          aria-label={`Select ${u.full_name}`}
                          onCheckedChange={(v) => toggleOne(u.id, Boolean(v))}
                        />
                      </TableCell>
                      <TableCell>
                        <div className="min-w-[170px]">
                          <div className="flex items-center gap-1.5">
                            <p className="text-xs font-semibold text-foreground">
                              {u.full_name}
                            </p>
                            <Badge
                              variant={isStudent ? "secondary" : "outline"}
                              className="rounded-full text-[10px]"
                            >
                              {u.role}
                            </Badge>
                          </div>
                          <p className="text-xs text-muted-foreground">{u.email}</p>
                        </div>
                      </TableCell>
                      <TableCell className="text-xs font-medium">
                        {u.department_code ?? "—"}
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground tabular-nums">
                        {isStudent
                          ? [u.class_name, u.semester, u.section ? `Sec ${u.section}` : null]
                              .filter(Boolean)
                              .join(" · ") || "—"
                          : u.designation ?? "Faculty"}
                      </TableCell>
                      <TableCell className="font-mono text-xs tabular-nums">
                        {u.roll_number ?? u.erp_id ?? "—"}
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={u.status} />
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            title="Edit record"
                            aria-label={`Edit ${u.full_name}`}
                            className="size-7 text-muted-foreground hover:bg-surface-muted hover:text-foreground"
                            disabled={busy}
                            onClick={() => openEdit(u)}
                          >
                            <Pencil className="size-3.5" />
                          </Button>
                          {isAdmin ? (
                            <span className="px-1 text-[11px] text-muted-foreground">
                              Protected
                            </span>
                          ) : (
                            <Button
                              type="button"
                              size="icon"
                              variant="ghost"
                              title="Delete record"
                              aria-label={`Delete ${u.full_name}`}
                              className="size-7 text-destructive hover:bg-destructive/10 hover:text-destructive"
                              disabled={busy}
                              onClick={() => setDeleteTarget(u)}
                            >
                              <Trash2 className="size-3.5" />
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border/60 pt-3 text-xs">
              <div className="flex items-center gap-2 text-muted-foreground tabular-nums">
                <span>
                  Page {safePage} of {totalPages} ({filteredUsers.length} records)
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
          </div>
        )}
      </CardContent>

      <ErpAddUserDialog
        open={addOpen}
        initialRole={addRole}
        departments={departments}
        batches={batches}
        onOpenChange={setAddOpen}
        onCreated={async () => {
          await loadDirectory();
          await onChanged?.();
        }}
      />

      {/* Edit Existing Record Dialog */}
      <Dialog open={Boolean(editTarget)} onOpenChange={(open) => !open && setEditTarget(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-base">
              Edit {editTarget?.role === "STUDENT" ? "Student" : "Faculty"}: {editTarget?.full_name}
            </DialogTitle>
            <DialogDescription className="text-xs">
              Update department, class, semester, section, or contact details directly in the database.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSaveEdit} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field>
                <FieldLabel className="text-xs">Full Name *</FieldLabel>
                <Input
                  value={editForm.full_name ?? ""}
                  onChange={(e) => setEditForm((f) => ({ ...f, full_name: e.target.value }))}
                  required
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Email *</FieldLabel>
                <Input
                  type="email"
                  value={editForm.email ?? ""}
                  onChange={(e) => setEditForm((f) => ({ ...f, email: e.target.value }))}
                  required
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Department</FieldLabel>
                <ErpDropdownField
                  value={editForm.department ?? ""}
                  onChange={(v) => setEditForm((f) => ({ ...f, department: v }))}
                  options={deptOptions}
                  placeholder="Select department"
                  noneLabel="Select department"
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Phone</FieldLabel>
                <Input
                  value={editForm.phone ?? ""}
                  onChange={(e) => setEditForm((f) => ({ ...f, phone: e.target.value }))}
                  placeholder="Optional phone"
                />
              </Field>
              {editTarget?.roles.includes("STUDENT") ? (
                <>
                  <Field>
                    <FieldLabel className="text-xs">Roll Number</FieldLabel>
                    <Input
                      value={editForm.roll_number ?? ""}
                      onChange={(e) => setEditForm((f) => ({ ...f, roll_number: e.target.value }))}
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Class</FieldLabel>
                    <ErpDropdownField
                      value={editForm.class_name ?? ""}
                      onChange={(v) => setEditForm((f) => ({ ...f, class_name: v }))}
                      options={classOptions}
                      placeholder="Select class"
                      noneLabel="Select class"
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Semester</FieldLabel>
                    <ErpDropdownField
                      value={editForm.semester ?? ""}
                      onChange={(v) => setEditForm((f) => ({ ...f, semester: v }))}
                      options={semesterOptions}
                      placeholder="Select semester"
                      noneLabel="Select semester"
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Section</FieldLabel>
                    <ErpDropdownField
                      value={editForm.section ?? ""}
                      onChange={(v) => setEditForm((f) => ({ ...f, section: v }))}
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
                      value={editForm.erp_id ?? ""}
                      onChange={(e) => setEditForm((f) => ({ ...f, erp_id: e.target.value }))}
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Designation</FieldLabel>
                    <Input
                      value={editForm.designation ?? ""}
                      onChange={(e) => setEditForm((f) => ({ ...f, designation: e.target.value }))}
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Max Groups</FieldLabel>
                    <Input
                      type="number"
                      min={1}
                      max={50}
                      value={editForm.max_groups ?? 4}
                      onChange={(e) =>
                        setEditForm((f) => ({ ...f, max_groups: Number(e.target.value) || 4 }))
                      }
                    />
                  </Field>
                  <Field>
                    <FieldLabel className="text-xs">Assign Role (Admin: Principal / HOD)</FieldLabel>
                    <Select
                      value={editRoleChoice}
                      onValueChange={(v) => setEditRoleChoice(v as "KEEP" | "PRINCIPAL" | "HOD")}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="KEEP">Keep Current ({editTarget?.role})</SelectItem>
                        <SelectItem value="HOD">HOD</SelectItem>
                        <SelectItem
                          value="PRINCIPAL"
                          disabled={Boolean(activePrincipal && activePrincipal.id !== editTarget?.id)}
                        >
                          {activePrincipal && activePrincipal.id !== editTarget?.id
                            ? `Principal (Assigned: ${activePrincipal.full_name})`
                            : "Principal"}
                        </SelectItem>
                      </SelectContent>
                    </Select>
                  </Field>
                </>
              )}
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setEditTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={savingEdit}>
                {savingEdit ? "Saving..." : "Save Changes"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmationDialog
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
        title="Remove account from database?"
        description={`This permanently removes ${deleteTarget?.full_name} (${deleteTarget?.email}) and their profile/membership records from the database.`}
        confirmLabel="Remove Permanently"
        destructive
        loading={busy}
        onConfirm={handleSingleDelete}
      />

      <ConfirmationDialog
        open={bulkDeleteOpen}
        onOpenChange={setBulkDeleteOpen}
        title={`Remove ${selectedIds.size} selected accounts?`}
        description="This permanently deletes the selected student/faculty records from the database. Administrator accounts are automatically protected."
        confirmLabel={`Remove ${selectedIds.size} Records`}
        destructive
        loading={busy}
        onConfirm={handleBulkDelete}
      />
    </Card>
  );
}
