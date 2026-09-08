import Link from "next/link";

import { Card } from "@/components/ui/primitives";

export default async function EmpresaPage({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  return (
    <div className="mx-auto max-w-lg space-y-4 py-12 text-center">
      <p className="text-3xl">🏢</p>
      <h1 className="text-lg font-semibold">Página da empresa — {ticker.toUpperCase()}</h1>
      <Card className="p-5 text-[13px] leading-relaxed text-secondary">
        A página completa da empresa (fundamentos, valuation, resultados, técnico) chega na{" "}
        <strong>Fase 2</strong>, quando integrarmos os dados da CVM e do Fundamentus.
        <br />
        <br />
        O ativo já existe no universo da plataforma e seus preços estão sendo coletados.
      </Card>
      <Link href="/" className="inline-block text-[13px] text-accent hover:underline">
        ← Voltar ao dashboard
      </Link>
    </div>
  );
}
