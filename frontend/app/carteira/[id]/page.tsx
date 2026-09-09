import { PortfolioDashboard } from "@/components/carteira/PortfolioDashboard";

export default async function CarteiraDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <PortfolioDashboard portfolioId={Number(id)} />;
}
