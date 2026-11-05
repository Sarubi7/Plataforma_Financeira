"use client";

import { clsx } from "clsx";

export type SortOrder = "asc" | "desc";

export function SortableHeader({
  label,
  field,
  sort,
  order,
  onSort,
  align = "left",
  className,
}: {
  label: string;
  field: string;
  sort: string;
  order: SortOrder;
  onSort: (field: string) => void;
  align?: "left" | "right";
  className?: string;
}) {
  const active = sort === field;
  return (
    <th
      className={clsx(
        "cursor-pointer select-none px-3 py-2 font-medium hover:text-primary",
        align === "right" ? "text-right" : "text-left",
        active && "text-primary",
        className,
      )}
      onClick={() => onSort(field)}
      title={`Ordenar por ${label}`}
    >
      <span className="inline-flex items-center gap-1">
        {label}
        <span className={clsx("text-[9px]", active ? "text-accent" : "text-muted/50")}>
          {active ? (order === "desc" ? "▼" : "▲") : "▲▼"}
        </span>
      </span>
    </th>
  );
}
