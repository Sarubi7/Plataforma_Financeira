import type {
  AssetList,
  AssetRow,
  CompanyOverview,
  CompareResponse,
  Composition,
  DataStatusRow,
  FinancialHistory,
  FundamentalsResponse,
  Performance,
  PortfolioListItem,
  PortfolioSummary,
  PriceSeries,
  RiskResponse,
  MarketBoard,
  MarketMap,
  MarketPulse,
  Movers,
  OverviewCard,
  RefreshResponse,
  ScoreResponse,
  ScreenerResult,
  TechnicalResponse,
  ValuationResponse,
  WhatChangedItem,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function get<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(0, "Não foi possível contatar a API.");
  }
  if (!res.ok) {
    throw new ApiError(res.status, `API respondeu ${res.status} em ${path}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  overview: () => get<OverviewCard[]>("/market/overview"),
  pulse: () => get<MarketPulse>("/market/pulse"),
  board: () => get<MarketBoard>("/market/board"),
  whatChanged: () => get<WhatChangedItem[]>("/market/what-changed"),
  movers: (limit = 6) => get<Movers>(`/market/movers?limit=${limit}`),
  marketMap: () => get<MarketMap>("/market/map"),
  indicatorHistory: (code: string, limit = 260) =>
    get<{ code: string; name: string; unit: string; points: { ref_date: string; value: number }[] }>(
      `/market/indicators/${code}/history?limit=${limit}`,
    ),
  assets: (query = "") => get<AssetList>(`/assets${query}`),
  asset: (ticker: string) => get<AssetRow>(`/assets/${ticker}`),
  companyOverview: (t: string) => get<CompanyOverview>(`/companies/${t}/overview`),
  companyFundamentals: (t: string) => get<FundamentalsResponse>(`/companies/${t}/fundamentals`),
  companyValuation: (t: string) => get<ValuationResponse>(`/companies/${t}/valuation`),
  companyScore: (t: string) => get<ScoreResponse>(`/companies/${t}/score`),
  companyHistory: (t: string) => get<FinancialHistory>(`/companies/${t}/history`),
  technical: (t: string, period: string) =>
    get<TechnicalResponse>(`/assets/${t}/technical?period=${period}`),
  prices: (t: string, period: string) =>
    get<PriceSeries>(`/assets/${t}/prices?period=${period}`),
  screener: (criteria: string, sort = "fundamental_score", order = "desc") =>
    get<ScreenerResult>(
      `/screener?criteria=${encodeURIComponent(criteria)}&sort=${sort}&order=${order}`,
    ),
  compare: (a: string, b: string) => get<CompareResponse>(`/compare?a=${a}&b=${b}`),
  portfolios: () => get<PortfolioListItem[]>("/portfolios"),
  portfolio: (id: number) => get<PortfolioSummary>(`/portfolios/${id}`),
  portfolioDefault: () => get<PortfolioSummary>("/portfolios/default"),
  createPortfolio: (name: string) =>
    get<PortfolioSummary>("/portfolios", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }),
  deletePortfolio: (id: number) => fetch(`${BASE}/portfolios/${id}`, { method: "DELETE" }),
  upsertPosition: (id: number, body: { ticker: string; quantity: number; avg_price?: number | null }) =>
    get<PortfolioSummary>(`/portfolios/${id}/positions`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  deletePosition: (id: number, ticker: string) =>
    get<PortfolioSummary>(`/portfolios/${id}/positions/${ticker}`, { method: "DELETE" }),
  portfolioPerformance: (id: number, period: string) =>
    get<Performance>(`/portfolios/${id}/performance?period=${period}`),
  portfolioComposition: (id: number) => get<Composition>(`/portfolios/${id}/composition`),
  portfolioRisk: (id: number, window = 252) =>
    get<RiskResponse>(`/portfolios/${id}/risk?window=${window}`),
  dataStatus: () => get<DataStatusRow[]>("/data/status"),
  refresh: () => get<RefreshResponse>("/data/refresh", { method: "POST" }),
};

export { BASE as API_BASE };
