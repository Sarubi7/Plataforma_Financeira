export function Sparkline({
  data,
  width = 96,
  height = 28,
  tone = "auto",
}: {
  data: number[];
  width?: number;
  height?: number;
  tone?: "auto" | "pos" | "neg" | "neutral";
}) {
  if (!data || data.length < 2) {
    return <div style={{ width, height }} className="rounded bg-surface-2/40" />;
  }
  const min = Math.min(...data);
  const max = Math.max(...data);
  const span = max - min || 1;
  const step = width / (data.length - 1);
  const pts = data
    .map((v, i) => `${(i * step).toFixed(1)},${(height - ((v - min) / span) * height).toFixed(1)}`)
    .join(" ");

  const resolved =
    tone === "auto" ? (data[data.length - 1] >= data[0] ? "pos" : "neg") : tone;
  const color =
    resolved === "pos"
      ? "var(--pos)"
      : resolved === "neg"
        ? "var(--neg)"
        : "var(--text-muted)";

  return (
    <svg width={width} height={height} className="overflow-visible">
      <polyline
        points={pts}
        fill="none"
        stroke={color}
        strokeWidth={1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
