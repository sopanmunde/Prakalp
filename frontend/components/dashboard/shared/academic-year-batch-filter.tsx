"use client";

import { useEffect, useMemo, useState } from "react";
import { Building2, CalendarDays, Filter, GraduationCap, Layers, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  buildClassOptions,
  buildSemesterOptions,
} from "@/components/dashboard/services/erp-attr-selects";
import {
  listAcademicYears,
  listBatches,
  listDepartments,
  type AcademicYearDto,
  type BatchDto,
  type DashboardScopeParams,
  type DepartmentDto,
} from "@/lib/backend-client";

export interface YearBatchFilterValue {
  academicYearId: string;
  departmentId: string;
  semester: string;
  className: string;
  batchId: string;
}

export const DEFAULT_SCOPE_FILTER: YearBatchFilterValue = {
  academicYearId: "ALL",
  departmentId: "ALL",
  semester: "ALL",
  className: "ALL",
  batchId: "ALL",
};

export function buildScopeApiParams(
  filter?: YearBatchFilterValue
): DashboardScopeParams {
  if (!filter) return {};
  return {
    academic_year_id:
      filter.academicYearId !== "ALL" ? filter.academicYearId : undefined,
    department_id:
      filter.departmentId !== "ALL" ? filter.departmentId : undefined,
    semester: filter.semester !== "ALL" ? filter.semester : undefined,
    class_name: filter.className !== "ALL" ? filter.className : undefined,
    batch_id: filter.batchId !== "ALL" ? filter.batchId : undefined,
  };
}

export function buildYearBatchQuery(filter?: YearBatchFilterValue): string {
  const sp = new URLSearchParams();
  const params = buildScopeApiParams(filter);
  if (params.academic_year_id) sp.set("academic_year_id", params.academic_year_id);
  if (params.department_id) sp.set("department_id", params.department_id);
  if (params.semester) sp.set("semester", params.semester);
  if (params.class_name) sp.set("class_name", params.class_name);
  if (params.batch_id) sp.set("batch_id", params.batch_id);
  return sp.toString();
}

export function AcademicYearBatchFilter({
  value,
  onChange,
}: {
  value: YearBatchFilterValue;
  onChange: (next: YearBatchFilterValue) => void;
}) {
  const [years, setYears] = useState<AcademicYearDto[]>([]);
  const [departments, setDepartments] = useState<DepartmentDto[]>([]);
  const [batches, setBatches] = useState<BatchDto[]>([]);

  useEffect(() => {
    let active = true;
    Promise.all([
      listAcademicYears().catch(() => [] as AcademicYearDto[]),
      listDepartments().catch(() => [] as DepartmentDto[]),
      listBatches().catch(() => [] as BatchDto[]),
    ]).then(([ys, ds, bs]) => {
      if (!active) return;
      setYears(ys);
      setDepartments(ds);
      setBatches(bs);
    });
    return () => {
      active = false;
    };
  }, []);

  const visibleBatches = useMemo(() => {
    return batches.filter((b) => {
      if (value.academicYearId !== "ALL" && b.academic_year_id !== value.academicYearId) {
        return false;
      }
      if (value.departmentId !== "ALL" && b.department_id !== value.departmentId) {
        return false;
      }
      return true;
    });
  }, [batches, value.academicYearId, value.departmentId]);

  const semesterOptions = useMemo(() => buildSemesterOptions(), []);
  const classOptions = useMemo(
    () =>
      buildClassOptions(batches, [
        "First Year",
        "Second Year",
        "Third Year",
        "Final Year",
      ]),
    [batches]
  );

  const hasActiveFilter =
    value.academicYearId !== "ALL" ||
    value.departmentId !== "ALL" ||
    value.semester !== "ALL" ||
    value.className !== "ALL" ||
    value.batchId !== "ALL";

  return (
    <div className="flex flex-wrap items-center gap-2 print:hidden">
      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
        <Filter className="size-4" />
        Filters
      </span>

      <Select
        value={value.academicYearId}
        onValueChange={(nextYear) =>
          onChange({ ...value, academicYearId: nextYear, batchId: "ALL" })
        }
      >
        <SelectTrigger className="h-8 w-40 text-xs" aria-label="Filter by academic year">
          <CalendarDays className="mr-1.5 size-3.5 text-muted-foreground" />
          <SelectValue placeholder="Academic Year" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="ALL">All Academic Years</SelectItem>
          {years.map((y) => (
            <SelectItem key={y.id} value={y.id}>
              {y.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={value.departmentId}
        onValueChange={(nextDept) =>
          onChange({ ...value, departmentId: nextDept, batchId: "ALL" })
        }
      >
        <SelectTrigger className="h-8 w-44 text-xs" aria-label="Filter by department">
          <Building2 className="mr-1.5 size-3.5 text-muted-foreground" />
          <SelectValue placeholder="Department" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="ALL">All Departments</SelectItem>
          {departments.map((d) => (
            <SelectItem key={d.id} value={d.id}>
              {d.code ? `${d.code} — ${d.name}` : d.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={value.semester}
        onValueChange={(nextSem) =>
          onChange({ ...value, semester: nextSem })
        }
      >
        <SelectTrigger className="h-8 w-36 text-xs" aria-label="Filter by semester">
          <Layers className="mr-1.5 size-3.5 text-muted-foreground" />
          <SelectValue placeholder="Semester" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="ALL">All Semesters</SelectItem>
          {semesterOptions.map((s) => (
            <SelectItem key={s.value} value={s.value}>
              {s.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={value.className}
        onValueChange={(nextClass) =>
          onChange({ ...value, className: nextClass })
        }
      >
        <SelectTrigger className="h-8 w-36 text-xs" aria-label="Filter by class">
          <GraduationCap className="mr-1.5 size-3.5 text-muted-foreground" />
          <SelectValue placeholder="Class" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="ALL">All Classes</SelectItem>
          {classOptions.map((c) => (
            <SelectItem key={c.value} value={c.value}>
              {c.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={value.batchId}
        onValueChange={(nextBatch) =>
          onChange({ ...value, batchId: nextBatch })
        }
      >
        <SelectTrigger className="h-8 w-40 text-xs" aria-label="Filter by batch">
          <SelectValue placeholder="Batch" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="ALL">All Batches</SelectItem>
          {visibleBatches.map((b) => (
            <SelectItem key={b.id} value={b.id}>
              {b.name}
              {b.semester ? ` (${b.semester})` : ""}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      {hasActiveFilter && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-8 px-2 text-xs text-muted-foreground"
          onClick={() => onChange(DEFAULT_SCOPE_FILTER)}
        >
          <X className="mr-1 size-3.5" />
          Reset
        </Button>
      )}
    </div>
  );
}
