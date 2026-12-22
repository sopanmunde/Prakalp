"use client";

import Link from "next/link";
import { Clock3, MailCheck, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function WaitingApprovalPage() {
  return (
    <div className="mx-auto flex min-h-[calc(100vh-5rem)] max-w-xl items-center justify-center px-4 py-12">
      <Card className="w-full shadow-lg">
        <CardHeader className="space-y-2 text-center">
          <div className="mx-auto flex size-12 items-center justify-center rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">
            <Clock3 className="size-6" />
          </div>
          <CardTitle className="text-2xl font-bold">Account Pending Approval</CardTitle>
          <CardDescription>
            Your registration has been submitted and is awaiting verification.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 text-sm text-muted-foreground">
          <div className="rounded-lg border bg-muted/40 p-4 space-y-2">
            <div className="flex items-center gap-2 font-medium text-foreground">
              <ShieldCheck className="size-4 text-primary" />
              <span>Who approves your account?</span>
            </div>
            <ul className="list-disc pl-5 space-y-1">
              <li>
                <strong>Students</strong> unmatched in the ERP roster are reviewed by the <strong>Admin / Coordinator</strong>.
              </li>
              <li>
                <strong>Faculty &amp; Coordinators</strong> are approved by their department <strong>HOD</strong>.
              </li>
              <li>
                <strong>HOD &amp; Principal</strong> accounts are approved by the <strong>Admin</strong>.
              </li>
            </ul>
          </div>
          <div className="flex items-center gap-2 rounded-lg border p-3 text-xs">
            <MailCheck className="size-4 shrink-0 text-emerald-500" />
            <span>You will receive an email notification once your account is activated.</span>
          </div>
        </CardContent>
        <CardFooter className="flex justify-center gap-3">
          <Button asChild variant="outline">
            <Link href="/">Back to Home</Link>
          </Button>
          <Button asChild>
            <Link href="/sign-in">Try Signing In</Link>
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
