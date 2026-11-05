"use client";

import Link from "next/link";
import { useState } from "react";

import {
  useExternalPortfolios,
  useImportExternalPortfolios,
  usePreviewExternalImport,
} from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

type EditableHouse = {
  house: string;
  tickers: string[];
  include: boolean;
};

function monthStr(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
}

export function ExternalPortfolioImporter() {
  const [url, setUrl] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [refMonth, setRefMonth] = useState(monthStr());
  const [editable, setEditable] = useState<EditableHouse[] | null>(null);
  const [addInput, setAddInput] = useState<Record<string, string>>({});

  const preview = usePreviewExternalImport();
  const doImport = useImportExternalPortfolios();
  const list = useExternalPortfolios();

  function runPreview() {
    if (!url.trim()) return;
    setEditable(null);
    preview.mutate(url.trim(), {
      onSuccess: (r) => {
        setSourceName(r.source_name);
        setEditable(r.houses.map((h) => ({ house: h.house, tickers: h.tickers, include: true })));
      },
    });
  }

  function removeTicker(houseIdx: number, ticker: string) {
    setEditable((cur) =>
      cur
        ? cur.map((h, i) =>
            i === houseIdx ? { ...h, tickers: h.tickers.filter((t) => t !== ticker) } : h,
          )
        : cur,
    );
  }

  function addTicker(houseIdx: number) {
    const raw = (addInput[houseIdx] ?? "").trim().toUpperCase();
    if (!raw) return;
    setEditable((cur) =>
      cur
        ? cur.map((h, i) =>
            i === houseIdx && !h.tickers.includes(raw)
              ? { ...h, tickers: [...h.tickers, raw] }
              : h,
          )
        : cur,
    );
    setAddInput((cur) => ({ ...cur, [houseIdx]: "" }));
  }

  function toggleHouse(houseIdx: number) {
    setEditable((cur) =>
      cur ? cur.map((h, i) => (i === houseIdx ? { ...h, include: !h.include } : h)) : cur,
    );
  }

  function runImport() {
    if (!editable) return;
    const houses = editable
      .filter((h) => h.include && h.tickers.length >= 3)
      .map((h) => ({ house: h.house, tickers: h.tickers }));
    if (houses.length === 0) return;
    doImport.mutate(
      { url: url.trim(), source_name: sourceName.trim() || "Fonte externa", reference_month: refMonth, houses },
      { onSuccess: () => setEditable(null) },
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
        <strong>Extração automática de texto, não dado oficial.</strong> O parser procura nomes de
        casas conhecidas e tickers explícitos em matérias públicas (Mais Retorno, Suno etc.).
        Empresas citadas sem o ticker no texto não são capturadas — revise e edite a lista antes de
        importar. Cada casa vira uma carteira de referência (peso igual entre os ativos,
        R$ 100.000 nocional) e passa a aparecer em Comparar Carteiras.
      </div>

      <Card className="space-y-3 p-4">
        <p className="text-[13px] font-semibold text-primary">Importar de um link</p>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex min-w-[320px] flex-1 flex-col gap-1">
            <span className="text-[10px] uppercase text-muted">URL da matéria</span>
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://www.suno.com.br/noticias/..."
              className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[10px] uppercase text-muted">Mês de referência</span>
            <input
              type="month"
              value={refMonth.slice(0, 7)}
              onChange={(e) => setRefMonth(`${e.target.value}-01`)}
              className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
            />
          </label>
          <button
            onClick={runPreview}
            disabled={preview.isPending || !url.trim()}
            className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
          >
            {preview.isPending ? "Buscando…" : "Pré-visualizar"}
          </button>
        </div>
        {preview.isError && (
          <p className="text-[12px] text-neg">
            Falha ao buscar: {(preview.error as Error)?.message ?? "erro desconhecido"}
          </p>
        )}
      </Card>

      {editable && (
        <Card className="space-y-4 p-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <label className="flex flex-col gap-1">
              <span className="text-[10px] uppercase text-muted">Nome da fonte</span>
              <input
                value={sourceName}
                onChange={(e) => setSourceName(e.target.value)}
                className="w-56 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
              />
            </label>
            <button
              onClick={runImport}
              disabled={doImport.isPending || editable.every((h) => !h.include || h.tickers.length < 3)}
              className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
            >
              {doImport.isPending ? "Importando…" : "Importar selecionadas"}
            </button>
          </div>
          {doImport.isError && (
            <p className="text-[12px] text-neg">
              Falha ao importar: {(doImport.error as Error)?.message ?? "erro desconhecido"}
            </p>
          )}
          {editable.length === 0 && (
            <EmptyState message="Nenhuma casa conhecida com tickers explícitos foi encontrada neste texto. Tente outro link." />
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            {editable.map((h, idx) => (
              <div
                key={h.house}
                className="rounded-md border border-border-subtle bg-surface-2/40 p-3"
              >
                <label className="mb-2 flex items-center gap-2 text-[13px] font-medium text-primary">
                  <input
                    type="checkbox"
                    checked={h.include}
                    onChange={() => toggleHouse(idx)}
                  />
                  {h.house}
                  {h.tickers.length < 3 && (
                    <span className="text-[10px] text-warn">mín. 3 ativos</span>
                  )}
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {h.tickers.map((t) => (
                    <span
                      key={t}
                      className="tnum flex items-center gap-1 rounded bg-surface-2 px-1.5 py-0.5 text-[11px] text-secondary"
                    >
                      {t}
                      <button
                        onClick={() => removeTicker(idx, t)}
                        className="text-muted hover:text-neg"
                        title="Remover"
                      >
                        ✕
                      </button>
                    </span>
                  ))}
                </div>
                <div className="mt-2 flex gap-1.5">
                  <input
                    value={addInput[idx] ?? ""}
                    onChange={(e) => setAddInput((cur) => ({ ...cur, [idx]: e.target.value }))}
                    onKeyDown={(e) => e.key === "Enter" && addTicker(idx)}
                    placeholder="Adicionar ticker…"
                    className="w-32 rounded-md border border-border-subtle bg-inset px-2 py-1 text-[11px]"
                  />
                  <button
                    onClick={() => addTicker(idx)}
                    className="rounded-md border border-border-subtle px-2 py-1 text-[11px] text-secondary hover:text-primary"
                  >
                    +
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <div>
        <p className="mb-2 text-[13px] font-semibold text-primary">Carteiras importadas</p>
        {list.isLoading ? (
          <LoadingCard rows={3} />
        ) : list.isError ? (
          <Card>
            <ErrorState error={list.error} onRetry={() => list.refetch()} />
          </Card>
        ) : !list.data || list.data.length === 0 ? (
          <Card>
            <EmptyState message="Nenhuma carteira de consultor importada ainda." />
          </Card>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {list.data.map((e) => (
              <Link key={e.id} href={`/carteira/${e.portfolio_id}`}>
                <Card className="p-3 transition-colors hover:border-border-strong">
                  <p className="text-[13px] font-medium text-primary">{e.house}</p>
                  <p className="text-[11px] text-muted">
                    {e.reference_month.slice(0, 7)} · {e.n_assets} ativos
                  </p>
                  <p className="mt-1 text-[10px] text-muted">
                    {e.source_name} · importado em {fmtDate(e.fetched_at.slice(0, 10))}
                  </p>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
