import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md space-y-3 py-20 text-center">
      <p className="text-3xl text-muted">◌</p>
      <h1 className="text-lg font-semibold">Módulo em desenvolvimento</h1>
      <p className="text-[13px] text-secondary">
        Esta seção ainda não faz parte da Versão 1. O roadmap está em{" "}
        <span className="font-mono">docs/00-visao-geral.md</span>.
      </p>
      <Link href="/" className="inline-block text-[13px] text-accent hover:underline">
        ← Voltar ao dashboard
      </Link>
    </div>
  );
}
