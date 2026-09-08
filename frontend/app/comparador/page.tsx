import { Comparator } from "@/components/empresas/Comparator";

export const metadata = { title: "Comparador — PIF" };

export default async function ComparadorPage({
  searchParams,
}: {
  searchParams: Promise<{ a?: string; b?: string }>;
}) {
  const { a, b } = await searchParams;
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Comparador</h1>
        <p className="text-[13px] text-muted">Duas empresas lado a lado.</p>
      </header>
      <Comparator initialA={(a ?? "").toUpperCase()} initialB={(b ?? "").toUpperCase()} />
    </div>
  );
}
