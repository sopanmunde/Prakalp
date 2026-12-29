"use client";

import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface WireframeCardProps {
  title: string;
  subtitle?: string;
  metric?: string | number;
  highlighted?: boolean;
  action?: ReactNode;
  children?: ReactNode;
  className?: string;
}

export function WireframeCard({
  title,
  subtitle,
  metric,
  action,
  children,
  className,
}: WireframeCardProps) {
  const hasMetric = metric !== undefined && metric !== null && metric !== "";
  const hasHeader = Boolean(title || subtitle || hasMetric || action);

  return (
    <Card
      className={cn(
        "h-full gap-0 py-0 shadow-xs transition-colors duration-150",
        className
      )}
    >
      {hasHeader && (
        <CardHeader className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 pb-0">
          <div className="min-w-0 space-y-0.5">
            {title && (
              <CardTitle className="text-base font-semibold leading-snug tracking-tight">
                {title}
              </CardTitle>
            )}
            {subtitle && (
              <CardDescription className="text-xs">{subtitle}</CardDescription>
            )}
          </div>
          {(hasMetric || action) && (
            <div className="flex shrink-0 items-center gap-2">
              {hasMetric && (
                <Badge
                  variant="secondary"
                  className="rounded-full font-mono text-xs tabular-nums"
                >
                  {metric}
                </Badge>
              )}
              {action}
            </div>
          )}
        </CardHeader>
      )}
      {children !== undefined && children !== null && (
        <CardContent className="flex-1 space-y-3 p-5">{children}</CardContent>
      )}
    </Card>
  );
}
