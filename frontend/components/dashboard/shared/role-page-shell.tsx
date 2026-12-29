"use client";

import type { ReactNode } from "react";
import type { RoleMenuConfig } from "@/lib/role-menus";
import {
  AcademicYearBatchFilter,
  type YearBatchFilterValue,
} from "@/components/dashboard/shared/academic-year-batch-filter";

interface RolePageShellProps {
  config?: RoleMenuConfig;
  activeView?: string;
  refreshing?: boolean;
  onRefresh?: () => void;
  actions?: ReactNode;
  yearBatchFilter?: YearBatchFilterValue;
  onYearBatchChange?: (next: YearBatchFilterValue) => void;
  children: ReactNode;
}

export function RolePageShell({
  actions,
  yearBatchFilter,
  onYearBatchChange,
  children,
}: RolePageShellProps) {
  return (
    <div className="space-y-6">
      {(actions || (yearBatchFilter && onYearBatchChange)) ? (
        <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
          <div>
            {yearBatchFilter && onYearBatchChange ? (
              <AcademicYearBatchFilter
                value={yearBatchFilter}
                onChange={onYearBatchChange}
              />
            ) : null}
          </div>
          {actions ? (
            <div className="flex flex-wrap items-center justify-end gap-2">
              {actions}
            </div>
          ) : null}
        </div>
      ) : null}
      {children}
    </div>
  );
}
