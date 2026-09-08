"use client";

import { useState } from "react";

import { clsx } from "clsx";

import type { SnapshotBand } from "@/lib/types";

const TONE: Record<string, string> = {
  Forte: "text-pos",
  Alto: "text-pos",
  Baixo: "text-pos", // baixo endividamento = bom
  Moderada: "text-warn",
  Moderado: "text-warn",
  Fraca: "text-neg",
  Elevado: "text-neg",
};

export function SnapshotBands({ bands }: { bands: SnapshotBand[] }) {
  const [open, setOpen] = useState<string | null>(null);

  if (bands.length === 0) {
    return <p className="text-[13px] text-muted">Sem dados suficientes para o snapshot.</p>;
  }

  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {bands.map((b) => (
        <div key={b.label} className="rounded-md border border-border-subtle bg-surface-2/40 p-3">
          <p className="text-[11px] uppercase tracking-wide text-muted">{b.label}</p>
          <p className={clsx("text-lg font-semibold", TONE[b.rating] ?? "text-primary")}>
            {b.rating}
          </p>
          <button
            onClick={() => setOpen(open === b.label ? null : b.label)}
            className="mt-1 text-[11px] text-accent hover:underline"
          >
            {open === b.label ? "ocultar" : "como foi calculado?"}
          </button>
          {open === b.label && (
            <ul className="mt-2 space-y-1 border-t border-border-subtle pt-2 text-[11px] text-secondary">
              {b.basis.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}
