"use client";

import * as React from "react";
import { Globe, MessageSquarePlus, Search, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { AcademicProjectCard } from "@/components/dashboard/shared/academic-project-card";
import { EmptyState } from "@/components/dashboard/shared/empty-state";
import { cpmsApi, listDepartments, registrationApi, type DepartmentDto, type ProjectDto } from "@/lib/backend-client";

type ConnectReq = Awaited<ReturnType<typeof cpmsApi.listMyConnectRequests>>[number];

export function PublicProjectsPanel() {
  const [projects, setProjects] = React.useState<ProjectDto[]>([]);
  const [departments, setDepartments] = React.useState<DepartmentDto[]>([]);
  const [connectRequests, setConnectRequests] = React.useState<ConnectReq[]>([]);
  const [q, setQ] = React.useState("");
  const [deptId, setDeptId] = React.useState<string>("all");
  const [loading, setLoading] = React.useState(true);

  const [connectProject, setConnectProject] = React.useState<ProjectDto | null>(null);
  const [connectMessage, setConnectMessage] = React.useState("");
  const [sendingConnect, setSendingConnect] = React.useState(false);

  const [consentTarget, setConsentTarget] = React.useState<ConnectReq | null>(null);
  const [shareEmail, setShareEmail] = React.useState(true);
  const [sharePhone, setSharePhone] = React.useState(false);
  const [agreed, setAgreed] = React.useState(false);
  const [submittingConsent, setSubmittingConsent] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const [projs, depts, reqs] = await Promise.all([
        registrationApi.listPublicProjects({
          q: q.trim() || undefined,
          department_id: deptId !== "all" ? deptId : undefined,
        }),
        listDepartments().catch(() => [] as DepartmentDto[]),
        cpmsApi.listMyConnectRequests().catch(() => [] as ConnectReq[]),
      ]);
      setProjects(projs);
      setDepartments(depts);
      setConnectRequests(reqs);
    } finally {
      setLoading(false);
    }
  }, [q, deptId]);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleSendConnect(e: React.FormEvent) {
    e.preventDefault();
    if (!connectProject || !connectMessage.trim()) return;
    setSendingConnect(true);
    try {
      await cpmsApi.createConnectRequest(connectProject.id, connectMessage.trim());
      toast.success("Connect request sent to the project group.");
      setConnectProject(null);
      setConnectMessage("");
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to send connect request.");
    } finally {
      setSendingConnect(false);
    }
  }

  async function handleConsentSubmit(consented: boolean) {
    if (!consentTarget) return;
    if (consented && !agreed) return;
    setSubmittingConsent(true);
    try {
      const shared_fields: string[] = [];
      if (consented) {
        if (shareEmail) shared_fields.push("email");
        if (sharePhone) shared_fields.push("phone");
      }
      await cpmsApi.submitConnectConsent(consentTarget.id, { consented, shared_fields });
      toast.success(consented ? "Consent saved. Your selected details are now shared." : "Declined sharing your details.");
      setConsentTarget(null);
      setAgreed(false);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save consent.");
    } finally {
      setSubmittingConsent(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-1 flex-wrap gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
            <Input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search public titles, abstracts, or domains..."
              className="pl-8 text-sm"
            />
          </div>
          <Select value={deptId} onValueChange={setDeptId}>
            <SelectTrigger className="w-56">
              <SelectValue placeholder="All Departments" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Departments</SelectItem>
              {departments.map((d) => (
                <SelectItem key={d.id} value={d.id}>
                  {d.name} ({d.code})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <Badge variant="secondary" className="text-xs">
          {projects.length} public proposal{projects.length === 1 ? "" : "s"}
        </Badge>
      </div>

      {loading ? (
        <p className="text-xs text-muted-foreground">Loading public proposals...</p>
      ) : projects.length === 0 ? (
        <EmptyState
          title="No public proposals found"
          description="Proposals approved as Public by the group, Guide, and HOD will appear here without student personal data."
          icon={Globe}
          compact
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => (
            <div key={p.id} className="flex flex-col gap-2">
              <AcademicProjectCard
                id={p.id}
                title={p.title}
                subtitle={`${p.group_name ?? "Group"}${p.department_name ? ` · ${p.department_name}` : ""}`}
                abstract={p.abstract}
                domain={p.domain}
                status={p.status}
                preferenceOrder={p.preference_order}
                visibility="PUBLIC"
                isSelected={p.is_selected}
                pdfFileName={p.pdf_file_name}
                pdfFileSize={p.pdf_file_size}
                badgeText="Public · Read-Only"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => setConnectProject(p)}
              >
                <MessageSquarePlus className="mr-1.5 size-3.5" />
                Request Connect with Team
              </Button>
            </div>
          ))}
        </div>
      )}

      {connectRequests.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="size-4 text-primary" />
              Project Connect Requests &amp; Individual Consents
            </CardTitle>
            <CardDescription>
              Only students who individually consent share their selected contact fields.
            </CardDescription>
          </CardHeader>
          <CardContent className="divide-y divide-border/60">
            {connectRequests.map((req) => (
              <div key={req.id} className="space-y-2 py-3 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium">{req.project_title}</p>
                    <p className="text-xs text-muted-foreground">
                      From: {req.requester_name} · Status: {req.status}
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setAgreed(false);
                      setConsentTarget(req);
                    }}
                  >
                    Manage My Consent
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">{req.message}</p>
                {req.consents.some((c) => c.consented) && (
                  <div className="space-y-1 border-l-2 border-border/80 pl-3 text-xs">
                    {req.consents
                      .filter((c) => c.consented)
                      .map((c) => (
                        <div key={c.student_id}>
                          <strong>{c.student_name}</strong>
                          {c.student_email ? ` · ${c.student_email}` : ""}
                          {c.student_phone ? ` · ${c.student_phone}` : ""}
                        </div>
                      ))}
                  </div>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Dialog open={Boolean(connectProject)} onOpenChange={(open) => !open && setConnectProject(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Request to Connect</DialogTitle>
            <DialogDescription>
              Send a message to the team behind &ldquo;{connectProject?.title}&rdquo;. Each student decides individually whether to share their contact details.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSendConnect} className="space-y-4">
            <Textarea
              value={connectMessage}
              onChange={(e) => setConnectMessage(e.target.value)}
              placeholder="Explain why you would like to connect with this project team..."
              rows={4}
              required
            />
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setConnectProject(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={sendingConnect}>
                {sendingConnect ? "Sending..." : "Send Request"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={Boolean(consentTarget)} onOpenChange={(open) => !open && setConsentTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Contact Sharing Consent</DialogTitle>
            <DialogDescription>
              {consentTarget?.requester_name} requested to connect regarding &ldquo;{consentTarget?.project_title}&rdquo;.
              Only the fields you check below will be shared with {consentTarget?.requester_name}.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-2 text-sm">
            <div className="space-y-2 border-t border-border/60 pt-3">
              <p className="text-xs font-medium text-muted-foreground">Select fields to share:</p>
              <div className="flex items-center gap-2">
                <Checkbox id="share-email" checked={shareEmail} onCheckedChange={(v) => setShareEmail(Boolean(v))} />
                <Label htmlFor="share-email">Email Address</Label>
              </div>
              <div className="flex items-center gap-2">
                <Checkbox id="share-phone" checked={sharePhone} onCheckedChange={(v) => setSharePhone(Boolean(v))} />
                <Label htmlFor="share-phone">Phone Number</Label>
              </div>
            </div>
            <div className="flex items-start gap-2 border-l-2 border-amber-500/60 py-1 pl-3">
              <Checkbox id="agree-share" checked={agreed} onCheckedChange={(v) => setAgreed(Boolean(v))} />
              <Label htmlFor="agree-share" className="text-xs leading-relaxed cursor-pointer">
                मैं यह जानकारी साझा करने के लिए सहमत हूँ (I agree to share the selected contact details with {consentTarget?.requester_name}.)
              </Label>
            </div>
          </div>
          <DialogFooter className="gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={submittingConsent}
              onClick={() => void handleConsentSubmit(false)}
            >
              Decline
            </Button>
            <Button
              type="button"
              disabled={!agreed || submittingConsent}
              onClick={() => void handleConsentSubmit(true)}
            >
              {submittingConsent ? "Saving..." : "Approve & Share Selected"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
