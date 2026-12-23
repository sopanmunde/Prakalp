"use client";

import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";

export interface DockItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}

export function Dock({
  items,
  className,
}: {
  items: DockItem[];
  className?: string;
}) {
  return (
    <nav
      aria-label="Quick navigation dock"
      className={cn(
        "fixed bottom-[calc(0.75rem+env(safe-area-inset-bottom))] left-1/2 z-40 max-w-[calc(100vw-1rem)] -translate-x-1/2 overflow-x-auto rounded-2xl border border-white/15 bg-black/85 px-1.5 py-1.5 shadow-lg backdrop-blur-md sm:bottom-5 sm:px-3 sm:py-2",
        className
      )}
    >
      <ul className="flex items-center gap-1 sm:gap-2">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.label} className="shrink-0">
              <Link
                href={item.href}
                aria-label={item.label}
                title={item.label}
                className="group flex size-9 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-white/80 transition-all duration-150 hover:border-white/25 hover:bg-white/15 hover:text-white active:scale-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white sm:size-10 sm:hover:-translate-y-1 sm:hover:scale-110"
              >
                <Icon className="size-4" />
                <span className="sr-only">{item.label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
