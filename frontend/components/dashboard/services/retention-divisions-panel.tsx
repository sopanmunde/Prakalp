"use client";

import * as React from "react";
import { useCallback, useEffect, useState } from "react";
import { Database, Layers, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { cpmsApi, type BatchDto } from "@/lib/backend-client";

export function RetentionDivisionsPanel({ batches = [] }: { batches?: BatchDto[] }) {
  const [settings, setSettings] = useState({
    marks_retention_years: 0,
    audit_log_retention_years: 10,
    approved_pdf_retention_years: 5,
    unselected_pdf_retention_years: 2,
  });
  const [candidates, setCandidates] = useState<{ item_type: string; item_id: string; label: string; created_at: string; age_days: number }[]>([]);
  const [previewed, setPreviewed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [executing, setExecuting] = useState(false);

  const [selectedBatchId, setSelectedBatchId] = useState<string>(batches[0]?.id ?? "");
  const [divisions, setDivisions] = useState<{ id: string; batch_id: string; name: string }[]>([]);
  const [newDivName, setNewDivName] = useState("");
  const [exportLogs, setExportLogs] = useState<{ id: string; export_type: string; file_format: string; record_count: number; created_at: string }[]>([]);

  const loadAll = useCallback(async () => {
    try {
      const [ret, divs, logs] = await Promise.all([
        cpmsApi.getRetentionSettings().catch(() => null),
        cpmsApi.listDivisions().catch(() => []),
        cpmsApi.listExportLogs().catch(() => []),
      ]);
      if (ret) setSettings(ret);
      setDivisions(divs);
      setExportLogs(logs);
    } catch {}
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleSaveSettings(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await cpmsApi.updateRetentionSettings(settings);
      setSettings(updated);
      toast.success("Retention policy updated.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save retention policy.");
    } finally {
      setSaving(false);
    }
  }

  async function handlePreviewCleanup() {
    try {
      const res = await cpmsApi.previewRetentionCleanup();
      setCandidates(res.candidates);
      setPreviewed(true);
      toast.info(`Found ${res.total_candidates} cleanup candidate(s).`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to preview cleanup.");
    }
  }

  async function handleExecuteCleanup() {
    setExecuting(true);
    try {
      const res = await cpmsApi.executeRetentionCleanup();
      toast.success(`Cleaned ${res.deleted_audits} audit log(s) and ${res.deleted_files} PDF(s).`);
      setPreviewed(false);
      setCandidates([]);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to execute cleanup.");
    } finally {
      setExecuting(false);
    }
  }

  async function handleCreateDivision(e: React.FormEvent) {
    e.preventDefault();
    const batchId = selectedBatchId || batches[0]?.id;
    if (!batchId || !newDivName.trim()) return;
    try {
      await cpmsApi.createDivision({ batch_id: batchId, name: newDivName.trim().toUpperCase() });
      toast.success(`Division ${newDivName.trim().toUpperCase()} added.`);
      setNewDivName("");
      await loadAll();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create division.");
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Database className="size-4 text-primary" />
            Data Retention Policy &amp; Admin-Approved Cleanup
          </CardTitle>
          <CardDescription>
            Configure retention windows in years (0 = keep forever). Nothing is deleted without previewing candidates and explicit Admin approval.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleSaveSettings} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field>
              <FieldLabel>Marks &amp; Results (Years)</FieldLabel>
              <Input
                type="number"
                min={0}
                value={settings.marks_retention_years}
                onChange={(e) => setSettings((s) => ({ ...s, marks_retention_years: Number(e.target.value) }))}
              />
            </Field>
            <Field>
              <FieldLabel>Audit Logs (Years)</FieldLabel>
              <Input
                type="number"
                min={0}
                value={settings.audit_log_retention_years}
                onChange={(e) => setSettings((s) => ({ ...s, audit_log_retention_years: Number(e.target.value) }))}
              />
            </Field>
            <Field>
              <FieldLabel>Approved PDFs (Years)</FieldLabel>
              <Input
                type="number"
                min={0}
                value={settings.approved_pdf_retention_years}
                onChange={(e) => setSettings((s) => ({ ...s, approved_pdf_retention_years: Number(e.target.value) }))}
              />
            </Field>
            <Field>
              <FieldLabel>Unselected PDFs (Years)</FieldLabel>
              <Input
                type="number"
                min={0}
                value={settings.unselected_pdf_retention_years}
                onChange={(e) => setSettings((s) => ({ ...s, unselected_pdf_retention_years: Number(e.target.value) }))}
              />
            </Field>
            <div className="sm:col-span-2 lg:col-span-4 flex flex-wrap gap-2">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving..." : "Save Retention Policy"}
              </Button>
              <Button type="button" variant="outline" onClick={() => void handlePreviewCleanup()}>
                Preview Cleanup Candidates
              </Button>
              {previewed && candidates.length > 0 && (
                <Button type="button" variant="destructive" disabled={executing} onClick={() => void handleExecuteCleanup()}>
                  <Trash2 className="mr-1.5 size-4" />
                  {executing ? "Deleting..." : `Approve & Delete ${candidates.length} Item(s)`}
                </Button>
              )}
            </div>
          </form>
          {previewed && (
            <div className="overflow-x-auto border-t border-border/60 pt-3">
              {candidates.length === 0 ? (
                <p className="text-xs text-muted-foreground">No records exceed the configured retention thresholds.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Category</TableHead>
                      <TableHead>Item</TableHead>
                      <TableHead>Created</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {candidates.map((c) => (
                      <TableRow key={`${c.item_type}-${c.item_id}`}>
                        <TableCell><Badge variant="outline">{c.item_type}</Badge></TableCell>
                        <TableCell className="text-xs">{c.label}</TableCell>
                        <TableCell className="text-xs text-muted-foreground">{new Date(c.created_at).toLocaleDateString()}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Layers className="size-4 text-primary" />
              Batch Divisions
            </CardTitle>
            <CardDescription>Manage structured divisions (A, B, C) per batch.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleCreateDivision} className="flex flex-wrap gap-2">
              <Select value={selectedBatchId || batches[0]?.id || ""} onValueChange={setSelectedBatchId}>
                <SelectTrigger className="w-48">
                  <SelectValue placeholder="Select batch" />
                </SelectTrigger>
                <SelectContent>
                  {batches.map((b) => (
                    <SelectItem key={b.id} value={b.id}>{b.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Input
                value={newDivName}
                onChange={(e) => setNewDivName(e.target.value)}
                placeholder="Division (e.g. A)"
                className="w-32"
              />
              <Button type="submit" size="sm">Add Division</Button>
            </form>
            {divisions.length === 0 ? (
              <EmptyState title="No divisions yet" description="Create divisions for your active batches." icon={Layers} compact />
            ) : (
              <div className="flex flex-wrap gap-2">
                {divisions.map((d) => {
                  const batchName = batches.find((b) => b.id === d.batch_id)?.name ?? "Batch";
                  return (
                    <Badge key={d.id} variant="secondary">
                      {batchName} · Div {d.name}
                    </Badge>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent Export Logs</CardTitle>
            <CardDescription>Audited CSV, Excel, PDF, and JSON exports.</CardDescription>
          </CardHeader>
          <CardContent>
            {exportLogs.length === 0 ? (
              <EmptyState title="No exports logged yet" description="Report and table exports will appear here." icon={Database} compact />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Type</TableHead>
                    <TableHead>Format</TableHead>
                    <TableHead>Rows</TableHead>
                    <TableHead>Date</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {exportLogs.slice(0, 8).map((log) => (
                    <TableRow key={log.id}>
                      <TableCell className="text-xs font-medium">{log.export_type}</TableCell>
                      <TableCell><Badge variant="outline">{log.file_format}</Badge></TableCell>
                      <TableCell className="text-xs">{log.record_count}</TableCell>
                      <TableCell className="text-xs text-muted-foreground">{new Date(log.created_at).toLocaleDateString()}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
