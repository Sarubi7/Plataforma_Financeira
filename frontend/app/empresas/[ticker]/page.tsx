import { CompanyPage } from "@/components/empresas/CompanyPage";

export default async function EmpresaPage({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  return <CompanyPage ticker={ticker.toUpperCase()} />;
}
