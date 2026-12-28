"use client";

import * as React from "react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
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
  type DirectoryUserCreatePayload,
  type DirectoryUserDto,
} from "@/lib/backend-client";

interface ErpAddUserDialogProps {
  open: boolean;
  initialRole?: "STUDENT" | "FACULTY";
  departments?: DepartmentDto[];
  batches?: BatchDto[];
  onOpenChange: (open: boolean) => void;
  onCreated?: (user: DirectoryUserDto) => void | Promise<void>;
}

const EMPTY_FORM = (role: "STUDENT" | "FACULTY"): DirectoryUserCreatePayload => ({
  role,
  full_name: "",
  email: "",
  phone: "",
  department: "",
  class_name: role === "STUDENT" ? "" : undefined,
  semester: role === "STUDENT" ? "" : undefined,
  section: role === "STUDENT" ? "" : undefined,
  roll_number: role === "STUDENT" ? "" : undefined,
  erp_id: "",
  designation: role === "FACULTY" ? "Assistant Professor" : undefined,
  max_groups: role === "FACULTY" ? 4 : undefined,
  admission_status: role === "STUDENT" ? "REGULAR" : undefined,
});

export function ErpAddUserDialog({
  open,
  initialRole = "STUDENT",
  departments = [],
  batches = [],
  onOpenChange,
  onCreated,
}: ErpAddUserDialogProps) {
  const [form, setForm] = useState<DirectoryUserCreatePayload>(() => EMPTY_FORM(initialRole));
  const [saving, setSaving] = useState(false);

  const deptOptions = buildDepartmentOptions(departments);
  const classOptions = buildClassOptions(batches);
  const semesterOptions = buildSemesterOptions();
  const sectionOptions = buildSectionOptions();

  useEffect(() => {
    if (open) {
      setForm(EMPTY_FORM(initialRole));
    }
  }, [open, initialRole]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const created = await cpmsApi.createDirectoryUser(form);
      toast.success(
        `Added ${form.role === "STUDENT" ? "student" : "faculty"} "${created.full_name}" to database.`
      );
      onOpenChange(false);
      await onCreated?.(created);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to insert record.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle className="text-base">
            Add Single {form.role === "STUDENT" ? "Student" : "Faculty"} Record
          </DialogTitle>
          <DialogDescription className="text-xs">
            Insert a single record directly into the database. Missing department, class, or section entries are created automatically.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field>
              <FieldLabel className="text-xs">Record Type</FieldLabel>
              <Select
                value={form.role}
                onValueChange={(v) => setForm(EMPTY_FORM(v as "STUDENT" | "FACULTY"))}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="STUDENT">Student</SelectItem>
                  <SelectItem value="FACULTY">Faculty</SelectItem>
                </SelectContent>
              </Select>
            </Field>
            <Field>
              <FieldLabel className="text-xs">Department</FieldLabel>
              <ErpDropdownField
                value={form.department ?? ""}
                onChange={(v) => setForm((f) => ({ ...f, department: v }))}
                options={deptOptions}
                placeholder="Select department"
                noneLabel="Select department"
                customPlaceholder="New dept code (e.g. AIML)"
              />
            </Field>
            <Field>
              <FieldLabel className="text-xs">Full Name *</FieldLabel>
              <Input
                value={form.full_name}
                onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
                placeholder={form.role === "STUDENT" ? "e.g. Aarav Sharma" : "e.g. Dr. Priya Nair"}
                required
              />
            </Field>
            <Field>
              <FieldLabel className="text-xs">Email *</FieldLabel>
              <Input
                type="email"
                value={form.email}
                onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                placeholder="name@college.edu"
                required
              />
            </Field>

            {form.role === "STUDENT" ? (
              <>
                <Field>
                  <FieldLabel className="text-xs">Roll Number *</FieldLabel>
                  <Input
                    value={form.roll_number ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, roll_number: e.target.value }))}
                    placeholder="e.g. CSE-2026-101"
                    required
                  />
                </Field>
                <Field>
                  <FieldLabel className="text-xs">Class</FieldLabel>
                  <ErpDropdownField
                    value={form.class_name ?? ""}
                    onChange={(v) => setForm((f) => ({ ...f, class_name: v }))}
                    options={classOptions}
                    placeholder="Select class"
                    noneLabel="Select class"
                    customPlaceholder="e.g. SY BTech"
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
                    customPlaceholder="e.g. SEM-9"
                  />
                </Field>
                <Field>
                  <FieldLabel className="text-xs">Section</FieldLabel>
                  <ErpDropdownField
                    value={form.section ?? ""}
                    onChange={(v) => setForm((f) => ({ ...f, section: v }))}
                    options={sectionOptions}
                    placeholder="Select section"
                    noneLabel="Select section"
                    customPlaceholder="e.g. G"
                  />
                </Field>
              </>
            ) : (
              <>
                <Field>
                  <FieldLabel className="text-xs">Faculty / ERP ID</FieldLabel>
                  <Input
                    value={form.erp_id ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, erp_id: e.target.value }))}
                    placeholder="e.g. FAC-201"
                  />
                </Field>
                <Field>
                  <FieldLabel className="text-xs">Designation</FieldLabel>
                  <Input
                    value={form.designation ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, designation: e.target.value }))}
                    placeholder="e.g. Associate Professor"
                  />
                </Field>
                <Field>
                  <FieldLabel className="text-xs">Max Groups</FieldLabel>
                  <Input
                    type="number"
                    min={1}
                    max={50}
                    value={form.max_groups ?? 4}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, max_groups: Number(e.target.value) || 4 }))
                    }
                  />
                </Field>
              </>
            )}

            <Field>
              <FieldLabel className="text-xs">Phone</FieldLabel>
              <Input
                value={form.phone ?? ""}
                onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))}
                placeholder="Optional phone"
              />
            </Field>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Inserting..." : `Insert ${form.role === "STUDENT" ? "Student" : "Faculty"}`}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
