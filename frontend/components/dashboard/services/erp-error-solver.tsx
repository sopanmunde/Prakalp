"use client";

import * as React from "react";
import { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Pencil,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
import {
  buildClassOptions,
  buildDepartmentOptions,
  buildSectionOptions,
  buildSemesterOptions,
  ErpDropdownField,
} from "@/components/dashboard/services/erp-attr-selects";
import {
  cpmsApi,
  type BatchDto,
  type DepartmentDto,
  type UploadBatchDetailDto,
  type UploadErrorDto,
  type UploadErrorFixPayload,
} from "@/lib/backend-client";

interface ErpErrorSolverProps {
  batch: UploadBatchDetailDto;
  departments?: DepartmentDto[];
  batches?: BatchDto[];
  onBatchUpdated: (updated: UploadBatchDetailDto) => void;
}

export function ErpErrorSolver({
  batch,
  departments = [],
  batches = [],
  onBatchUpdated,
}: ErpErrorSolverProps) {
  const deptOptions = buildDepartmentOptions(departments);
  const classOptions = buildClassOptions(batches);
  const semesterOptions = buildSemesterOptions();
  const sectionOptions = buildSectionOptions();
  const isCompleted = batch.status === "COMPLETED";
  const [busyId, setBusyId] = useState<string | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [showDefaults, setShowDefaults] = useState(false);
  const [clearAllOpen, setClearAllOpen] = useState(false);

  const [defDept, setDefDept] = useState("");
  const [defClass, setDefClass] = useState("");
  const [defSem, setDefSem] = useState("");
  const [defSec, setDefSec] = useState("");
  const [defRole, setDefRole] = useState("KEEP");

  const [editing, setEditing] = useState<UploadErrorDto | null>(null);
  const [form, setForm] = useState<UploadErrorFixPayload>({});

  const groupedErrors = useMemo(() => {
    const map = new Map<
      number,
      {
        row_number: number;
        primary: UploadErrorDto;
        messages: string[];
        fields: string[];
      }
    >();
    for (const err of batch.errors) {
      const existing = map.get(err.row_number);
      if (!existing) {
        map.set(err.row_number, {
          row_number: err.row_number,
          primary: err,
          messages: [err.error_message],
          fields: err.field_name ? [err.field_name] : [],
        });
      } else {
        existing.messages.push(err.error_message);
        if (err.field_name && !existing.fields.includes(err.field_name)) {
          existing.fields.push(err.field_name);
        }
      }
    }
    return Array.from(map.values()).sort((a, b) => a.row_number - b.row_number);
  }, [batch.errors]);

  function openFixModal(err: UploadErrorDto) {
    const raw = err.raw_row ?? {};
    setEditing(err);
    setForm({
      full_name: String(raw.full_name ?? ""),
      email: String(raw.email ?? ""),
      roll_number: String(raw.roll_number ?? ""),
      erp_id: String(raw.erp_id ?? ""),
      department: String(raw.department ?? ""),
      class_name: String(raw.class_name ?? ""),
      semester: String(raw.semester ?? ""),
      section: String(raw.section ?? ""),
      phone: String(raw.phone ?? ""),
      role: String(raw.role ?? (batch.import_type === "MENTOR" || batch.import_type === "FACULTY" ? "MENTOR" : "STUDENT")),
      designation: String(raw.designation ?? ""),
    });
  }

  async function handleSaveFix(e: React.FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setBusyId(editing.id);
    try {
      const updated = await cpmsApi.fixImportError(batch.id, editing.id, form);
      onBatchUpdated(updated);
      const stillHasRow = updated.errors.some(
        (x) => x.row_number === editing.row_number
      );
      if (stillHasRow) {
        toast.warning(`Row #${editing.row_number} still has validation issues.`);
      } else {
        toast.success(`Row #${editing.row_number} fixed and moved to preview.`);
      }
      setEditing(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save fix.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleDeleteRow(err: UploadErrorDto) {
    setBusyId(err.id);
    try {
      const updated = await cpmsApi.deleteImportError(batch.id, err.id);
      onBatchUpdated(updated);
      toast.success(`Removed invalid row #${err.row_number} from batch.`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to remove row.");
    } finally {
      setBusyId(null);
    }
  }

  async function runBulkAction(
    action: "DELETE_ALL" | "AUTO_TRIM_EMAILS" | "APPLY_DEFAULTS"
  ) {
    setBulkBusy(true);
    try {
      const updated = await cpmsApi.bulkActionImportErrors(batch.id, {
        action,
        department: action === "APPLY_DEFAULTS" && defDept.trim() ? defDept.trim() : undefined,
        class_name: action === "APPLY_DEFAULTS" && defClass.trim() ? defClass.trim() : undefined,
        semester: action === "APPLY_DEFAULTS" && defSem.trim() ? defSem.trim() : undefined,
        section: action === "APPLY_DEFAULTS" && defSec.trim() ? defSec.trim() : undefined,
        role: action === "APPLY_DEFAULTS" && defRole !== "KEEP" ? defRole : undefined,
      });
      onBatchUpdated(updated);
      if (action === "DELETE_ALL") {
        toast.success("All invalid error rows removed from this batch.");
      } else if (action === "AUTO_TRIM_EMAILS") {
        toast.success("Cleaned email whitespace/case and re-validated error rows.");
      } else {
        toast.success("Applied defaults to missing fields and re-validated rows.");
        setShowDefaults(false);
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Bulk error action failed.");
    } finally {
      setBulkBusy(false);
    }
  }

  if (groupedErrors.length === 0) {
    return (
      <EmptyState
        icon={CheckCircle2}
        title="No validation errors"
        description="Every row passed schema, email, and role validation."
      />
    );
  }

  return (
    <div className="space-y-4">
      {/* Solver Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 pb-3">
        <p className="text-xs text-muted-foreground">
          Fix invalid rows inline to move them into the batch, apply quick fixes, or download and re-upload.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isCompleted || bulkBusy}
            onClick={() => void runBulkAction("AUTO_TRIM_EMAILS")}
          >
            <Sparkles className="mr-1.5 size-3.5" />
            Auto-Fix Emails
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isCompleted || bulkBusy}
            onClick={() => setShowDefaults((v) => !v)}
          >
            <Wand2 className="mr-1.5 size-3.5" />
            Fill Defaults
          </Button>
          <Button type="button" variant="outline" size="sm" asChild>
            <a href={`/api/backend/admin/imports/batches/${batch.id}/errors-csv`}>
              <Download className="mr-1.5 size-3.5" />
              Error CSV
            </a>
          </Button>
          <Button
            type="button"
            variant="destructive"
            size="sm"
            disabled={isCompleted || bulkBusy}
            onClick={() => setClearAllOpen(true)}
          >
            <Trash2 className="mr-1.5 size-3.5" />
            Remove All ({groupedErrors.length})
          </Button>
        </div>
      </div>

      {/* Expandable Fill-Defaults Toolbar (directly on card surface) */}
      {showDefaults && !isCompleted && (
        <div className="grid gap-3 border-b border-border/60 pb-4 sm:grid-cols-2 lg:grid-cols-6">
          <Field>
            <FieldLabel className="text-xs">Default Dept</FieldLabel>
            <ErpDropdownField
              value={defDept}
              onChange={setDefDept}
              options={deptOptions}
              placeholder="Keep"
              noneLabel="Keep existing"
              className="h-8 text-xs"
            />
          </Field>
          <Field>
            <FieldLabel className="text-xs">Default Class</FieldLabel>
            <ErpDropdownField
              value={defClass}
              onChange={setDefClass}
              options={classOptions}
              placeholder="Keep"
              noneLabel="Keep existing"
              className="h-8 text-xs"
            />
          </Field>
          <Field>
            <FieldLabel className="text-xs">Default Sem</FieldLabel>
            <ErpDropdownField
              value={defSem}
              onChange={setDefSem}
              options={semesterOptions}
              placeholder="Keep"
              noneLabel="Keep existing"
              className="h-8 text-xs"
            />
          </Field>
          <Field>
            <FieldLabel className="text-xs">Default Sec</FieldLabel>
            <ErpDropdownField
              value={defSec}
              onChange={setDefSec}
              options={sectionOptions}
              placeholder="Keep"
              noneLabel="Keep existing"
              className="h-8 text-xs"
            />
          </Field>
          <Field>
            <FieldLabel className="text-xs">Default Role</FieldLabel>
            <Select value={defRole} onValueChange={setDefRole}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="KEEP">Keep existing</SelectItem>
                <SelectItem value="STUDENT">STUDENT</SelectItem>
                <SelectItem value="MENTOR">MENTOR</SelectItem>
              </SelectContent>
            </Select>
          </Field>
          <div className="flex items-end">
            <Button
              type="button"
              size="sm"
              className="h-8 w-full text-xs"
              disabled={bulkBusy}
              onClick={() => void runBulkAction("APPLY_DEFAULTS")}
            >
              Apply &amp; Re-validate
            </Button>
          </div>
        </div>
      )}

      {/* Upgraded Errors Table */}
      <div className="overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-16">Row</TableHead>
              <TableHead>Name &amp; Email</TableHead>
              <TableHead>Fields</TableHead>
              <TableHead>Validation Issue</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {groupedErrors.map((g) => {
              const raw = g.primary.raw_row ?? {};
              return (
                <TableRow key={g.row_number} className="hover:bg-surface-muted/40">
                  <TableCell className="font-mono text-xs tabular-nums">
                    #{g.row_number}
                  </TableCell>
                  <TableCell>
                    <div className="min-w-[160px]">
                      <p className="text-xs font-semibold text-foreground">
                        {String(raw.full_name || "—")}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {String(raw.email || "No email")}
                      </p>
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1">
                      {g.fields.length > 0 ? (
                        g.fields.map((f) => (
                          <Badge key={f} variant="secondary" className="text-[11px]">
                            {f}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <ul className="space-y-0.5 text-xs text-destructive">
                      {g.messages.map((m, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
                          <span>{m}</span>
                        </li>
                      ))}
                    </ul>
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="h-7 gap-1 text-xs"
                        disabled={isCompleted || busyId === g.primary.id}
                        onClick={() => openFixModal(g.primary)}
                      >
                        <Pencil className="size-3" />
                        Fix Row
                      </Button>
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        aria-label={`Remove error row ${g.row_number}`}
                        className="size-7 text-destructive hover:bg-destructive/10 hover:text-destructive"
                        disabled={isCompleted || busyId === g.primary.id}
                        onClick={() => void handleDeleteRow(g.primary)}
                      >
                        <Trash2 className="size-3.5" />
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {/* Inline Row Fix Dialog */}
      <Dialog open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-base">
              Fix Error Row #{editing?.row_number}
            </DialogTitle>
            <DialogDescription className="text-xs">
              Correct the fields below and re-validate immediately. Valid rows move straight into the auto-sorted preview.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSaveFix} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field>
                <FieldLabel className="text-xs">Full Name *</FieldLabel>
                <Input
                  value={form.full_name ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
                  required
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Email *</FieldLabel>
                <Input
                  type="email"
                  value={form.email ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                  required
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Role</FieldLabel>
                <Select
                  value={form.role ?? "STUDENT"}
                  onValueChange={(v) => setForm((f) => ({ ...f, role: v }))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="STUDENT">STUDENT</SelectItem>
                    <SelectItem value="MENTOR">MENTOR</SelectItem>
                    <SelectItem value="HOD">HOD</SelectItem>
                    <SelectItem value="COORDINATOR">COORDINATOR</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
              <Field>
                <FieldLabel className="text-xs">
                  {form.role === "STUDENT" ? "Roll Number *" : "Mentor / ERP ID"}
                </FieldLabel>
                <Input
                  value={form.role === "STUDENT" ? (form.roll_number ?? "") : (form.erp_id ?? "")}
                  onChange={(e) =>
                    setForm((f) =>
                      form.role === "STUDENT"
                        ? { ...f, roll_number: e.target.value }
                        : { ...f, erp_id: e.target.value }
                    )
                  }
                  placeholder={form.role === "STUDENT" ? "e.g. CSE-2026-101" : "e.g. FAC-101"}
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Department</FieldLabel>
                <ErpDropdownField
                  value={form.department ?? ""}
                  onChange={(v) => setForm((f) => ({ ...f, department: v }))}
                  options={deptOptions}
                  placeholder="Select department"
                  noneLabel="Select department"
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Class / Batch</FieldLabel>
                <ErpDropdownField
                  value={form.class_name ?? ""}
                  onChange={(v) => setForm((f) => ({ ...f, class_name: v }))}
                  options={classOptions}
                  placeholder="Select class"
                  noneLabel="Select class"
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Semester</FieldLabel>
                <ErpDropdownField
                  value={form.semester ?? ""}
                  onChange={(v) => setForm((f) => ({ ...f, semester: v }))}
                  options={semesterOptions}
                  placeholder="Select semester"
                  noneLabel="Select semester"
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Section / Division</FieldLabel>
                <ErpDropdownField
                  value={form.section ?? ""}
                  onChange={(v) => setForm((f) => ({ ...f, section: v }))}
                  options={sectionOptions}
                  placeholder="Select section"
                  noneLabel="Select section"
                />
              </Field>
              <Field>
                <FieldLabel className="text-xs">Phone</FieldLabel>
                <Input
                  value={form.phone ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))}
                  placeholder="Optional phone"
                />
              </Field>
              {form.role !== "STUDENT" && (
                <Field>
                  <FieldLabel className="text-xs">Designation</FieldLabel>
                  <Input
                    value={form.designation ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, designation: e.target.value }))}
                    placeholder="e.g. Assistant Professor"
                  />
                </Field>
              )}
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setEditing(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={Boolean(busyId)}>
                {busyId ? "Re-validating..." : "Save & Re-validate"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmationDialog
        open={clearAllOpen}
        onOpenChange={setClearAllOpen}
        title="Remove all error rows?"
        description={`This removes all ${groupedErrors.length} invalid row(s) from batch "${batch.file_name}". Valid and duplicate rows remain untouched.`}
        confirmLabel="Remove All Errors"
        destructive
        loading={bulkBusy}
        onConfirm={() => runBulkAction("DELETE_ALL")}
      />
    </div>
  );
}
