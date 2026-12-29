"use client";

import * as React from "react";
import { Settings } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { registrationApi, type ProposalSettingsPublicDto } from "@/lib/backend-client";

export function CoordinatorSettingsPanel() {
  const [cfg, setCfg] = React.useState<ProposalSettingsPublicDto | null>(null);
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    void registrationApi.getSettings().then(setCfg).catch(() => {});
  }, []);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!cfg) return;
    setSaving(true);
    try {
      const updated = await registrationApi.updateSettings({
        edit_window_hours: cfg.edit_window_hours,
      });
      setCfg(updated);
      toast.success("Editing window updated.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  }

  if (!cfg) return <p className="text-xs text-muted-foreground">Loading cycle settings...</p>;

  return (
    <Card className="gap-0 py-0 shadow-xs">
      <CardHeader className="space-y-0.5 px-5 pt-5 pb-0">
        <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
          <Settings className="size-4 text-primary" />
          Project Cycle &amp; Proposal Configuration
        </CardTitle>
        <CardDescription className="text-xs">
          Configure the post-submission editing window. Proposal counts and PDF limits are managed by Admin.
        </CardDescription>
      </CardHeader>
      <CardContent className="p-5">
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field>
              <FieldLabel className="text-xs">Minimum Proposals</FieldLabel>
              <Select value={String(cfg.min_proposals)} disabled onValueChange={(v) => setCfg({ ...cfg, min_proposals: Number(v) })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="1">1</SelectItem>
                  <SelectItem value="2">2</SelectItem>
                  <SelectItem value="3">3 (Default)</SelectItem>
                </SelectContent>
              </Select>
            </Field>
            <Field>
              <FieldLabel className="text-xs">Maximum Proposals</FieldLabel>
              <Select value={String(cfg.max_proposals)} disabled onValueChange={(v) => setCfg({ ...cfg, max_proposals: Number(v) })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="1">1</SelectItem>
                  <SelectItem value="2">2</SelectItem>
                  <SelectItem value="3">3 (Default)</SelectItem>
                </SelectContent>
              </Select>
            </Field>
            <Field>
              <FieldLabel className="text-xs">Max PDF Size</FieldLabel>
              <Select value={String(cfg.max_pdf_size_kb)} disabled onValueChange={(v) => setCfg({ ...cfg, max_pdf_size_kb: Number(v) })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="150">150 KB</SelectItem>
                  <SelectItem value="200">200 KB (Default)</SelectItem>
                </SelectContent>
              </Select>
            </Field>
            <Field>
              <FieldLabel className="text-xs">Editing Window (Hours)</FieldLabel>
              <Input
                type="number"
                min={1}
                max={720}
                value={cfg.edit_window_hours}
                onChange={(e) => setCfg({ ...cfg, edit_window_hours: Number(e.target.value) || 48 })}
              />
            </Field>
          </div>
          <Button type="submit" disabled={saving}>
            {saving && <Spinner className="mr-1.5 size-3.5" />}
            Save Configuration
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
