import { clsx } from "clsx";

import { scoreTone } from "@/lib/format";

export function ScoreBadge({
  score,
  size = "sm",
}: {
  score: number | null | undefined;
  size?: "sm" | "lg";
}) {
  const tone = scoreTone(score);
  return (
    <span
      className={clsx(
        "tnum inline-flex items-center justify-center rounded font-semibold",
        size === "sm" ? "min-w-9 px-1.5 py-0.5 text-[12px]" : "min-w-14 px-3 py-1 text-lg",
        tone === "pos" && "bg-[var(--pos-bg)] text-pos",
        tone === "warn" && "bg-[var(--warn-bg)] text-warn",
        tone === "neg" && "bg-[var(--neg-bg)] text-neg",
        tone === "flat" && "bg-surface-2 text-muted",
      )}
    >
      {score == null ? "—" : Math.round(score)}
    </span>
  );
}
