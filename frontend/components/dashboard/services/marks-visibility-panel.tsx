"use client";

import { useEffect, useState } from "react";
import { Eye, EyeOff, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { cpmsApi, type MarksVisibilityDto } from "@/lib/backend-client";

export function MarksVisibilityPanel({
  departmentId,
}: {
  mode?: "ADMIN" | "HOD";
  departmentId?: string | null;
}) {
  const [rows, setRows] = useState<MarksVisibilityDto[]>([]);

  useEffect(() => {
    let active = true;
    cpmsApi
      .listMarksVisibility()
      .then((list) => {
        if (!active) return;
        setRows(
          departmentId
            ? list.filter(
                (r) => !r.department_id || r.department_id === departmentId
              )
            : list
        );
      })
      .catch(() => {
        // ignore if permission not present
      });
    return () => {
      active = false;
    };
  }, [departmentId]);

  return (
    <Card className="gap-0 py-0 shadow-xs">
      <CardHeader className="space-y-0.5 px-5 pt-5 pb-0">
        <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
          <ShieldCheck className="size-4 text-primary" />
          Marks Visibility
        </CardTitle>
        <CardDescription className="text-xs">
          Marks become visible to students automatically as soon as the HOD locks and publishes them below.
        </CardDescription>
      </CardHeader>

      <CardContent className="p-5">
        {rows.length === 0 ? (
          <EmptyState
            icon={EyeOff}
            title="No published visibility records yet"
            description="Lock and publish project marks as HOD to make them visible to students immediately."
            compact
          />
        ) : (
          <div className="overflow-x-auto rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Department</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Updated</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="font-medium">
                      {r.department_name ?? "All Departments"}
                    </TableCell>
                    <TableCell>
                      <Badge variant={r.is_visible ? "default" : "secondary"}>
                        {r.is_visible ? (
                          <>
                            <Eye className="mr-1 size-3" /> Visible
                          </>
                        ) : (
                          <>
                            <EyeOff className="mr-1 size-3" /> Hidden
                          </>
                        )}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      {r.updated_at ? new Date(r.updated_at).toLocaleDateString() : "—"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
