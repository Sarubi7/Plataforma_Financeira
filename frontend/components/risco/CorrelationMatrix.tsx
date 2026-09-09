"use client";

function color(rho: number): string {
  // 1 -> vermelho forte, 0 -> neutro, -1 -> azul
  const a = Math.min(Math.abs(rho), 1);
  if (rho >= 0) return `rgba(239,68,68,${(0.1 + a * 0.55).toFixed(2)})`;
  return `rgba(59,130,246,${(0.1 + a * 0.55).toFixed(2)})`;
}

export function CorrelationMatrix({
  tickers,
  matrix,
}: {
  tickers: string[];
  matrix: number[][];
}) {
  if (tickers.length < 2) {
    return <p className="p-4 text-[12px] text-muted">Poucos ativos para a matriz de correlação.</p>;
  }
  return (
    <div className="overflow-x-auto p-1">
      <table className="tnum text-[11px]">
        <thead>
          <tr>
            <th className="p-1" />
            {tickers.map((t) => (
              <th key={t} className="p-1 font-medium text-muted">
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={tickers[i]}>
              <td className="p-1 pr-2 text-right font-medium text-muted">{tickers[i]}</td>
              {row.map((rho, j) => (
                <td
                  key={j}
                  className="h-8 w-10 border border-black/10 text-center text-primary"
                  style={{ backgroundColor: i === j ? "var(--bg-surface-2)" : color(rho) }}
                  title={`${tickers[i]} × ${tickers[j]}: ${rho.toFixed(2)}`}
                >
                  {i === j ? "—" : rho.toFixed(2)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
