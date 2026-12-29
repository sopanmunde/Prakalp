"use client";

import * as React from "react";
import { useState } from "react";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { BatchDto, DepartmentDto } from "@/lib/backend-client";

export const STANDARD_DEPARTMENTS = ["CSE", "ECE", "ME", "IT", "CIVIL", "AIDS", "EE"];
export const STANDARD_CLASSES = [
  "First Year",
  "Second Year",
  "Third Year",
  "Final Year",
  "BE",
  "BTech",
  "MCA",
  "MTech",
];
export const STANDARD_SEMESTERS = [
  "SEM-1",
  "SEM-2",
  "SEM-3",
  "SEM-4",
  "SEM-5",
  "SEM-6",
  "SEM-7",
  "SEM-8",
];
export const STANDARD_SECTIONS = ["A", "B", "C", "D", "E", "F"];

export interface DropdownOption {
  value: string;
  label: string;
}

export function buildDepartmentOptions(
  departments: DepartmentDto[] = [],
  extras: string[] = []
): DropdownOption[] {
  const seen = new Set<string>();
  const out: DropdownOption[] = [];
  for (const d of departments) {
    const code = d.code.trim().toUpperCase();
    if (!code || seen.has(code)) continue;
    seen.add(code);
    out.push({ value: code, label: d.name && d.name !== code ? `${code} — ${d.name}` : code });
  }
  for (const raw of [...STANDARD_DEPARTMENTS, ...extras]) {
    const code = raw.trim().toUpperCase();
    if (!code || seen.has(code)) continue;
    seen.add(code);
    out.push({ value: code, label: code });
  }
  return out.sort((a, b) => a.value.localeCompare(b.value));
}

export function buildClassOptions(
  batches: BatchDto[] = [],
  extras: string[] = []
): DropdownOption[] {
  const seen = new Set<string>();
  const out: DropdownOption[] = [];
  const rawNames = [
    ...STANDARD_CLASSES,
    ...batches.map((b) => b.name.replace(/\s*\(SEM-\d+\)\s*$/i, "").trim()),
    ...extras,
  ];
  for (const name of rawNames) {
    const clean = name.trim();
    if (!clean) continue;
    const key = clean.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({ value: clean, label: clean });
  }
  return out;
}

export function buildSemesterOptions(extras: string[] = []): DropdownOption[] {
  const seen = new Set<string>();
  const out: DropdownOption[] = [];
  for (const s of [...STANDARD_SEMESTERS, ...extras]) {
    const clean = s.trim().toUpperCase();
    if (!clean || seen.has(clean)) continue;
    seen.add(clean);
    out.push({ value: clean, label: clean });
  }
  return out;
}

export function buildSectionOptions(extras: string[] = []): DropdownOption[] {
  const seen = new Set<string>();
  const out: DropdownOption[] = [];
  for (const s of [...STANDARD_SECTIONS, ...extras]) {
    const clean = s.trim().toUpperCase();
    if (!clean || seen.has(clean)) continue;
    seen.add(clean);
    out.push({ value: clean, label: `Section ${clean}` });
  }
  return out;
}

const CUSTOM_SENTINEL = "__CUSTOM__";
const NONE_SENTINEL = "__NONE__";

interface ErpDropdownFieldProps {
  value: string;
  onChange: (value: string) => void;
  options: DropdownOption[];
  placeholder: string;
  noneLabel?: string;
  allowCustom?: boolean;
  customPlaceholder?: string;
  className?: string;
}

export function ErpDropdownField({
  value,
  onChange,
  options,
  placeholder,
  noneLabel,
  allowCustom = true,
  customPlaceholder = "Enter custom value...",
  className,
}: ErpDropdownFieldProps) {
  const [customMode, setCustomMode] = useState(false);

  const normalized = value.trim();
  const hasMatch = options.some(
    (o) => o.value.toLowerCase() === normalized.toLowerCase()
  );
  const effectiveValue = customMode
    ? CUSTOM_SENTINEL
    : !normalized
      ? noneLabel
        ? NONE_SENTINEL
        : ""
      : hasMatch
        ? options.find((o) => o.value.toLowerCase() === normalized.toLowerCase())!.value
        : normalized;

  if (customMode) {
    return (
      <div className="flex gap-1.5">
        <Input
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={customPlaceholder}
          className={className}
        />
        <button
          type="button"
          onClick={() => setCustomMode(false)}
          className="shrink-0 rounded-md border border-border px-2 text-xs text-muted-foreground hover:bg-surface-muted hover:text-foreground"
        >
          List
        </button>
      </div>
    );
  }

  return (
    <Select
      value={effectiveValue}
      onValueChange={(next) => {
        if (next === CUSTOM_SENTINEL) {
          setCustomMode(true);
          return;
        }
        if (next === NONE_SENTINEL) {
          onChange("");
          return;
        }
        onChange(next);
      }}
    >
      <SelectTrigger className={className}>
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {noneLabel && <SelectItem value={NONE_SENTINEL}>{noneLabel}</SelectItem>}
        {options.map((opt) => (
          <SelectItem key={opt.value} value={opt.value}>
            {opt.label}
          </SelectItem>
        ))}
        {normalized && !hasMatch && (
          <SelectItem value={normalized}>{normalized}</SelectItem>
        )}
        {allowCustom && (
          <SelectItem value={CUSTOM_SENTINEL}>+ Custom / New...</SelectItem>
        )}
      </SelectContent>
    </Select>
  );
}
