"use client";

import * as React from "react";
import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { BellRing, FolderPlus, UserPlus, Users } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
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
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { apiFetch, cpmsApi } from "@/lib/backend-client";

type UnassignedStudent = Awaited<ReturnType<typeof cpmsApi.listUnassignedStudents>>[number];

export function CoordinatorToolsPanel() {
  const [unassigned, setUnassigned] = useState<UnassignedStudent[]>([]);
  const [loading, setLoading] = useState(true);
  const [lateOpen, setLateOpen] = useState(false);
  const [lateName, setLateName] = useState("");
  const [lateEmail, setLateEmail] = useState("");
  const [lateRoll, setLateRoll] = useState("");
  const [latePhone, setLatePhone] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [checkingOverdue, setCheckingOverdue] = useState(false);
  const [creatingGroup, setCreatingGroup] = useState(false);

  const loadUnassigned = useCallback(async () => {
    setLoading(true);
    try {
      const list = await cpmsApi.listUnassignedStudents();
      setUnassigned(list);
    } catch {
      setUnassigned([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadUnassigned();
  }, [loadUnassigned]);

  async function handleLateStudent(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await cpmsApi.addLateStudent({
        full_name: lateName.trim(),
        email: lateEmail.trim(),
        roll_number: lateRoll.trim(),
        phone: latePhone.trim() || undefined,
      });
      toast.success("Late admission student added and notified.");
      setLateOpen(false);
      setLateName("");
      setLateEmail("");
      setLateRoll("");
      setLatePhone("");
      await loadUnassigned();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add late student.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCheckOverdue() {
    setCheckingOverdue(true);
    try {
      const res = await cpmsApi.checkOverdueMilestones();
      toast.success(`Checked ${res.overdue_milestones} overdue milestone(s); sent ${res.notifications_sent} alert(s).`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to check overdue milestones.");
    } finally {
      setCheckingOverdue(false);
    }
  }

  async function handleCreateGroupFromSelection(selected: UnassignedStudent[], clearSelection: () => void) {
    if (selected.length === 0) return;
    setCreatingGroup(true);
    try {
      const groupName = `Coord Group ${new Date().toISOString().slice(11, 19)}`;
      const created = await apiFetch<{ id: string }>("/groups", {
        method: "POST",
        body: JSON.stringify({
          name: groupName,
          department_id: selected[0].department_id ?? undefined,
          max_members: Math.max(4, selected.length),
        }),
      });
      for (let i = 0; i < selected.length; i++) {
        const s = selected[i];
        await apiFetch(`/groups/${created.id}/members`, {
          method: "POST",
          body: JSON.stringify({
            user_id: s.user_id,
            first_name: s.full_name.split(" ")[0] || s.full_name,
            last_name: s.full_name.split(" ").slice(1).join(" ") || "-",
            roll_no: s.roll_number || "N/A",
            email: s.email,
            contact: "N/A",
            is_leader: i === 0,
          }),
        });
      }
      toast.success(`Created '${groupName}' with ${selected.length} student(s).`);
      clearSelection();
      await loadUnassigned();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to form group from selected students.");
    } finally {
      setCreatingGroup(false);
    }
  }

  const columns: ColumnDef<UnassignedStudent>[] = [
    { accessorKey: "full_name", header: "Student" },
    {
      accessorKey: "roll_number",
      header: "Roll Number",
      cell: ({ row }) => row.original.roll_number || "—",
    },
    { accessorKey: "email", header: "Email" },
    {
      accessorKey: "section",
      header: "Section",
      cell: ({ row }) => row.original.section ?? "—",
    },
  ];

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2 text-base">
            <Users className="size-4 text-primary" />
            Ungrouped Students &amp; Late Admission
          </CardTitle>
          <CardDescription>
            Select ungrouped students to form a new group, add late admissions, or trigger overdue milestone reminders.
          </CardDescription>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => void handleCheckOverdue()} disabled={checkingOverdue}>
            <BellRing className="mr-1.5 size-3.5" />
            {checkingOverdue ? "Checking..." : "Send Overdue Reminders"}
          </Button>
          <Button size="sm" onClick={() => setLateOpen(true)}>
            <UserPlus className="mr-1.5 size-3.5" />
            Add Late Student
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p className="text-xs text-muted-foreground">Loading ungrouped students...</p>
        ) : (
          <DataTable
            columns={columns}
            data={unassigned}
            searchKey="full_name"
            searchPlaceholder="Search ungrouped students..."
            enableRowSelection
            pageSize={6}
            bulkActions={(selected, clearSelection) => (
              <Button
                size="sm"
                disabled={creatingGroup}
                onClick={() => void handleCreateGroupFromSelection(selected, clearSelection)}
              >
                <FolderPlus className="mr-1.5 size-3.5" />
                {creatingGroup ? "Creating..." : `Form Group (${selected.length})`}
              </Button>
            )}
            emptyState={
              <EmptyState
                title="All active students are grouped"
                description="Every active student in your department has been placed in a group."
                icon={Users}
                compact
              />
            }
          />
        )}
      </CardContent>

      <Dialog open={lateOpen} onOpenChange={setLateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Late Admission Student</DialogTitle>
            <DialogDescription>
              Registers a late-admission student into your department &amp; batch and logs an audit entry.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleLateStudent} className="space-y-3">
            <Field>
              <FieldLabel>Full Name</FieldLabel>
              <Input value={lateName} onChange={(e) => setLateName(e.target.value)} required />
            </Field>
            <Field>
              <FieldLabel>Personal Email</FieldLabel>
              <Input type="email" value={lateEmail} onChange={(e) => setLateEmail(e.target.value)} required />
            </Field>
            <Field>
              <FieldLabel>Roll Number</FieldLabel>
              <Input value={lateRoll} onChange={(e) => setLateRoll(e.target.value)} required />
            </Field>
            <Field>
              <FieldLabel>Phone (optional)</FieldLabel>
              <Input value={latePhone} onChange={(e) => setLatePhone(e.target.value)} />
            </Field>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setLateOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={submitting}>{submitting ? "Adding..." : "Add Student"}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
