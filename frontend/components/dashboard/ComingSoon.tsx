import { Card } from "@/components/ui/primitives";

export function ComingSoon({
  title,
  phase,
  description,
}: {
  title: string;
  phase: string;
  description: string;
}) {
  return (
    <Card className="flex flex-col gap-1.5 border-dashed p-4">
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-secondary">{title}</span>
        <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[9px] uppercase tracking-wide text-muted">
          {phase}
        </span>
      </div>
      <p className="text-[12px] leading-relaxed text-muted">{description}</p>
    </Card>
  );
}
