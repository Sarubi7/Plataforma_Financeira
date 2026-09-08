import { clsx } from "clsx";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={clsx(
        "rounded-[var(--radius-card)] border border-border-subtle bg-surface",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function SectionHeader({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="mb-3 flex items-end justify-between gap-3">
      <div>
        <h2 className="text-[15px] font-semibold tracking-tight text-primary">{title}</h2>
        {hint && <p className="text-[12px] text-muted">{hint}</p>}
      </div>
      {action}
    </div>
  );
}

export function Tag({
  tone = "neutral",
  children,
}: {
  tone?: "neutral" | "pos" | "neg" | "warn" | "info";
  children: React.ReactNode;
}) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide",
        {
          "bg-surface-2 text-muted": tone === "neutral",
          "bg-[var(--pos-bg)] text-pos": tone === "pos",
          "bg-[var(--neg-bg)] text-neg": tone === "neg",
          "bg-[var(--warn-bg)] text-warn": tone === "warn",
          "bg-accent-weak/50 text-info": tone === "info",
        },
      )}
    >
      {children}
    </span>
  );
}

export function Delta({ value, className }: { value: number | null | undefined; className?: string }) {
  if (value == null || Number.isNaN(value)) {
    return <span className={clsx("tnum text-muted", className)}>—</span>;
  }
  const tone = Math.abs(value) < 0.005 ? "flat" : value > 0 ? "pos" : "neg";
  const nf = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    signDisplay: "exceptZero",
  });
  return (
    <span
      className={clsx(
        "tnum font-medium",
        tone === "pos" && "text-pos",
        tone === "neg" && "text-neg",
        tone === "flat" && "text-secondary",
        className,
      )}
    >
      {nf.format(value)}%
    </span>
  );
}
