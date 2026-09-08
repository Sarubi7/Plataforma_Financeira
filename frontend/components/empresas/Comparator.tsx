"use client";

import Link from "next/link";
import { useState } from "react";

import { clsx } from "clsx";

import { useAssets, useCompare } from "@/lib/hooks";
import { fmtMetric } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { ErrorState, LoadingCard } from "@/components/ui/states";

function TickerPicker({
  value,
  onChange,
  options,
  label,
}: {
  value: string;
  onChange: (v: string) => void;
  options: { ticker: string; name: string }[];
  label: string;
}) {
  return (
    <label className="flex flex-1 flex-col gap-1">
      <span className="text-[11px] uppercase tracking-wide text-muted">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-border-subtle bg-inset px-3 py-2 text-[14px]"
      >
        <option value="">selecione…</option>
        {options.map((o) => (
          <option key={o.ticker} value={o.ticker}>
            {o.ticker} — {o.name}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Comparator({ initialA = "", initialB = "" }: { initialA?: string; initialB?: string }) {
  const [a, setA] = useState(initialA);
  const [b, setB] = useState(initialB);
  const { data: universe } = useAssets("?type=STOCK&limit=500");
  const cmp = useCompare(a, b);

  const options = (universe?.items ?? [])
    .filter((r) => r.type === "STOCK" || r.type === "UNIT")
    .map((r) => ({ ticker: r.ticker, name: r.name }));

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap gap-3 p-4">
        <TickerPicker value={a} onChange={setA} options={options} label="Empresa A" />
        <TickerPicker value={b} onChange={setB} options={options} label="Empresa B" />
      </Card>

      {!a || !b ? (
        <Card className="p-8 text-center text-[13px] text-muted">
          Selecione duas empresas para comparar.
        </Card>
      ) : cmp.isLoading ? (
        <LoadingCard rows={8} />
      ) : cmp.isError || !cmp.data ? (
        <Card>
          <ErrorState error={cmp.error} onRetry={() => cmp.refetch()} />
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-[13px]">
            <thead>
              <tr className="border-b border-border-subtle">
                <th className="px-4 py-3 text-left text-[11px] uppercase text-muted">Métrica</th>
                <th className="px-4 py-3 text-right">
                  <Link href={`/empresas/${cmp.data.a.ticker}`} className="font-semibold text-primary hover:underline">
                    {cmp.data.a.ticker}
                  </Link>
                  <span className="block text-[10px] font-normal text-muted">{cmp.data.a.name}</span>
                </th>
                <th className="px-4 py-3 text-right">
                  <Link href={`/empresas/${cmp.data.b.ticker}`} className="font-semibold text-primary hover:underline">
                    {cmp.data.b.ticker}
                  </Link>
                  <span className="block text-[10px] font-normal text-muted">{cmp.data.b.name}</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {cmp.data.rows.map((row) => (
                <tr key={row.key}>
                  <td className="px-4 py-2.5 text-secondary">{row.label}</td>
                  <td
                    className={clsx(
                      "tnum px-4 py-2.5 text-right",
                      row.better === "a" ? "font-semibold text-pos" : "text-primary",
                    )}
                  >
                    {fmtMetric(row.a, row.unit)}
                  </td>
                  <td
                    className={clsx(
                      "tnum px-4 py-2.5 text-right",
                      row.better === "b" ? "font-semibold text-pos" : "text-primary",
                    )}
                  >
                    {fmtMetric(row.b, row.unit)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      <p className="text-[10px] text-muted">
        Destaque verde = valor mais favorável na métrica (sem juízo sobre a empresa como um todo).
        Não é recomendação.
      </p>
    </div>
  );
}
