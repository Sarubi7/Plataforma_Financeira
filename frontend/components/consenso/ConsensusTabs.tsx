"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { ConsensusRankingView } from "./ConsensusRankingView";
import { ConsensusAnalysisView } from "./ConsensusAnalysisView";

type Tab = "ranking" | "analise";

export function ConsensusTabs() {
  const [tab, setTab] = useState<Tab>("ranking");

  const btn = (id: Tab, label: string) => (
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
    </button>
  );

  return (
    <div className="space-y-4">
      <div className="flex gap-1 border-b border-border-subtle">
        {btn("ranking", "Ranking")}
        {btn("analise", "Análise gráfica")}
      </div>
      {tab === "ranking" ? <ConsensusRankingView /> : <ConsensusAnalysisView />}
    </div>
  );
}
