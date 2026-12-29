"use client";

import { useEffect, useMemo, useState } from "react";
import { CalendarDays, Filter } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  listAcademicYears,
  listBatches,
  type AcademicYearDto,
  type BatchDto,
} from "@/lib/backend-client";

export interface YearBatchFilterValue {
  academicYearId: string;
  batchId: string;
}

export function buildYearBatchQuery(filter?: YearBatchFilterValue): string {
  const sp = new URLSearchParams();
  if (filter?.academicYearId && filter.academicYearId !== "ALL") {
    sp.set("academic_year_id", filter.academicYearId);
  }
  if (filter?.batchId && filter.batchId !== "ALL") {
    sp.set("batch_id", filter.batchId);
  }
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
  const [batches, setBatches] = useState<BatchDto[]>([]);

  useEffect(() => {
    let active = true;
    Promise.all([
      listAcademicYears().catch(() => [] as AcademicYearDto[]),
      listBatches().catch(() => [] as BatchDto[]),
    ]).then(([ys, bs]) => {
      if (!active) return;
      setYears(ys);
      setBatches(bs);
    });
    return () => {
      active = false;
    };
  }, []);

  const visibleBatches = useMemo(() => {
    if (value.academicYearId === "ALL") return batches;
    return batches.filter((b) => b.academic_year_id === value.academicYearId);
  }, [batches, value.academicYearId]);

  if (years.length === 0 && batches.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-2 print:hidden">
      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
        <Filter className="size-4" />
        Scope
      </span>
      <Select
        value={value.academicYearId}
        onValueChange={(nextYear) =>
          onChange({ academicYearId: nextYear, batchId: "ALL" })
        }
      >
        <SelectTrigger className="h-8 w-40 text-xs" aria-label="Filter by academic year">
          <CalendarDays className="mr-1.5 size-3.5 text-muted-foreground" />
          <SelectValue placeholder="All years" />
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
        value={value.batchId}
        onValueChange={(nextBatch) =>
          onChange({ ...value, batchId: nextBatch })
        }
      >
        <SelectTrigger className="h-8 w-44 text-xs" aria-label="Filter by batch">
          <SelectValue placeholder="All batches" />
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
    </div>
  );
}
