"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { useSnapshots } from "@/lib/hooks";
import { OptimalPortfolioView } from "./OptimalPortfolioView";
import { SnapshotHistory } from "./SnapshotHistory";

type Tab = "atual" | "historico";

export function ModelPortfolioTabs() {
  const [tab, setTab] = useState<Tab>("atual");
  const { data: snaps } = useSnapshots();

  const btn = (id: Tab, label: string, badge?: number) => (
    <button
      key={id}
      onClick={() => setTab(id)}
      className={clsx(
        "-mb-px border-b-2 px-3 py-2 text-[13px] font-medium transition-colors",
        tab === id
          ? "border-accent text-primary"
          : "border-transparent text-muted hover:text-secondary",
      )}
    >
      {label}
      {badge != null && badge > 0 && (
        <span className="ml-1.5 rounded bg-surface-2 px-1.5 py-0.5 text-[10px] text-muted">{badge}</span>
      )}
    </button>
  );

  return (
    <div className="space-y-4">
      <div className="flex gap-1 border-b border-border-subtle">
        {btn("atual", "Carteira atual")}
        {btn("historico", "Histórico", snaps?.length)}
      </div>
      {tab === "atual" ? <OptimalPortfolioView /> : <SnapshotHistory />}
    </div>
  );
}
