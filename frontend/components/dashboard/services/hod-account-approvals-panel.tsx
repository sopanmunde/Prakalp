"use client";

import * as React from "react";
import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { CheckCircle2, ShieldCheck, Users, XCircle } from "lucide-react";
import { toast } from "sonner";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { cpmsApi, type DepartmentDto, type UserDto } from "@/lib/backend-client";

export function HodAccountApprovalsPanel({ department }: { department?: DepartmentDto | null }) {
  const [pending, setPending] = useState<UserDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [minSize, setMinSize] = useState(department?.min_group_size ?? 1);
  const [maxSize, setMaxSize] = useState(department?.max_group_size ?? 4);
  const [savingSize, setSavingSize] = useState(false);
  const [confirmTarget, setConfirmTarget] = useState<{ user: UserDto; decision: "APPROVE" | "REJECT" } | null>(null);

  const loadPending = useCallback(async () => {
    setLoading(true);
    try {
      const list = await cpmsApi.listHodPendingAccounts();
      setPending(list);
    } catch {
      setPending([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPending();
  }, [loadPending]);

  useEffect(() => {
    if (department) {
      setMinSize(department.min_group_size ?? 1);
      setMaxSize(department.max_group_size ?? 4);
    }
  }, [department]);

  async function handleConfirmDecision() {
    if (!confirmTarget) return;
    const { user, decision } = confirmTarget;
    try {
      await cpmsApi.decideHodPendingAccount(user.id, { decision });
      toast.success(`Account ${decision === "APPROVE" ? "approved" : "rejected"}.`);
      setConfirmTarget(null);
      await loadPending();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to process decision.");
    }
  }

  async function handleSaveGroupSize(e: React.FormEvent) {
    e.preventDefault();
    if (!department) return;
    setSavingSize(true);
    try {
      await cpmsApi.updateDepartmentGroupSize(department.id, {
        min_group_size: minSize,
        max_group_size: maxSize,
      });
      toast.success("Department group size limits updated.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update group size limits.");
    } finally {
      setSavingSize(false);
    }
  }

  const columns: ColumnDef<UserDto>[] = [
    { accessorKey: "full_name", header: "Name" },
    { accessorKey: "email", header: "Email" },
    {
      id: "roles",
      header: "Requested Roles",
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-1">
          {row.original.roles.map((r) => (
            <Badge key={r} variant="secondary" className="text-[10px]">{r}</Badge>
          ))}
        </div>
      ),
    },
    {
      id: "actions",
      header: () => <div className="text-right">Action</div>,
      cell: ({ row }) => (
        <div className="flex justify-end gap-2">
          <Button size="sm" variant="outline" onClick={() => setConfirmTarget({ user: row.original, decision: "APPROVE" })}>
            <CheckCircle2 className="mr-1 size-3.5 text-emerald-500" />
            Approve
          </Button>
          <Button size="sm" variant="outline" onClick={() => setConfirmTarget({ user: row.original, decision: "REJECT" })}>
            <XCircle className="mr-1 size-3.5 text-destructive" />
            Reject
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="size-4 text-primary" />
            Pending Faculty &amp; Coordinator Accounts
          </CardTitle>
          <CardDescription>
            HOD approves or rejects Faculty and Coordinator registrations within your department.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-xs text-muted-foreground">Loading pending requests...</p>
          ) : (
            <DataTable
              columns={columns}
              data={pending}
              searchKey="full_name"
              searchPlaceholder="Search applicant..."
              pageSize={5}
              emptyState={
                <EmptyState
                  title="No pending staff accounts"
                  description="New Faculty and Coordinator registrations in your department will appear here."
                  icon={ShieldCheck}
                  compact
                />
              }
            />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Users className="size-4 text-primary" />
            Department Group Size
          </CardTitle>
          <CardDescription>
            Set minimum and maximum student members per group for {department?.name ?? "your department"}.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!department ? (
            <p className="text-xs text-muted-foreground">Department scope unavailable.</p>
          ) : (
            <form onSubmit={handleSaveGroupSize} className="space-y-4">
              <Field>
                <FieldLabel>Minimum Members</FieldLabel>
                <Input type="number" min={1} max={10} value={minSize} onChange={(e) => setMinSize(Number(e.target.value))} />
              </Field>
              <Field>
                <FieldLabel>Maximum Members</FieldLabel>
                <Input type="number" min={1} max={10} value={maxSize} onChange={(e) => setMaxSize(Number(e.target.value))} />
              </Field>
              <Button type="submit" className="w-full" disabled={savingSize}>
                {savingSize ? "Saving..." : "Save Group Size Limits"}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>

      <AlertDialog open={Boolean(confirmTarget)} onOpenChange={(open) => !open && setConfirmTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {confirmTarget?.decision === "APPROVE" ? "Approve Staff Account?" : "Reject Staff Account?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirmTarget?.decision === "APPROVE"
                ? `Activate ${confirmTarget.user.full_name} (${confirmTarget.user.email}) for your department?`
                : `Reject the account request from ${confirmTarget?.user.full_name} (${confirmTarget?.user.email})?`}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={() => void handleConfirmDecision()}>
              Confirm {confirmTarget?.decision === "APPROVE" ? "Approval" : "Rejection"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
