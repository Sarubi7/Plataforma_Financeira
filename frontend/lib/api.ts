import type {
  AssetList,
  AssetRow,
  CompanyOverview,
  CompareResponse,
  Composition,
  DataStatusRow,
  ConsensusRanking,
  ConsensusResponse,
  ConsensusSummary,
  DcfAssumptions,
  DcfResponse,
  ExternalPortfolioItem,
  FairValueResponse,
  FinancialHistory,
  FundamentalsResponse,
  OpportunityMatrix,
  Performance,
  PortfolioCompare,
  PortfolioListItem,
  PortfolioOptimization,
  PortfolioSummary,
  PositionsBulkResult,
  PriceSeries,
  RiskResponse,
  Watchlist,
  WatchlistListItem,
  WatchlistMovements,
  MarketBoard,
  MarketMap,
  MarketPulse,
  Movers,
  OptimalPortfolio,
  SnapshotCompare,
  SnapshotDetail,
  SnapshotSummary,
  OverviewCard,
  PreviewImportResult,
  RefreshResponse,
  ScoreResponse,
  ScreenerResult,
  TechnicalResponse,
  ValuationResponse,
  WhatChangedItem,
} from "./types";

const BASE =
  typeof window === "undefined"
    ? process.env.PIF_API_INTERNAL ?? "http://localhost:8000"
    : process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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
  companyFairValue: (t: string) => get<FairValueResponse>(`/companies/${t}/fair-value`),
  companyFairValueDcf: (t: string, body: DcfAssumptions) =>
    get<DcfResponse>(`/companies/${t}/fair-value/dcf`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  companyConsensus: (t: string) => get<ConsensusResponse>(`/companies/${t}/consensus`),
  consensusRanking: (params: {
    limit?: number;
    sort?: string;
    order?: "asc" | "desc";
    min_analysts?: number;
    min_reliability?: string;
    sector?: string;
    search?: string;
    min_market_cap?: number;
  }) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") q.set(k, String(v));
    }
    return get<ConsensusRanking>(`/consensus/ranking?${q.toString()}`);
  },
  consensusSummary: () => get<ConsensusSummary>("/consensus/summary"),
  opportunityMatrix: (params: {
    limit?: number;
    sector?: string;
    classification?: string;
    min_portfolios?: number;
    only_own?: boolean;
    search?: string;
    sort?: string;
    order?: "asc" | "desc";
  }) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") q.set(k, String(v));
    }
    return get<OpportunityMatrix>(`/opportunities/matrix?${q.toString()}`);
  },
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
  comparePortfolios: (ids: number[], window: number) =>
    get<PortfolioCompare>(`/portfolios/compare?ids=${ids.join(",")}&window=${window}`),
  portfolioDefault: () => get<PortfolioSummary>("/portfolios/default"),
  createPortfolio: (name: string) =>
    get<PortfolioSummary>("/portfolios", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }),
  deletePortfolio: async (id: number) => {
    let res: Response;
    try {
      res = await fetch(`${BASE}/portfolios/${id}`, { method: "DELETE" });
    } catch {
      throw new ApiError(0, "Não foi possível contatar a API.");
    }
    if (!res.ok) throw new ApiError(res.status, `API respondeu ${res.status} em /portfolios/${id}`);
  },
  upsertPosition: (id: number, body: { ticker: string; quantity: number; avg_price?: number | null }) =>
    get<PortfolioSummary>(`/portfolios/${id}/positions`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  deletePosition: (id: number, ticker: string) =>
    get<PortfolioSummary>(`/portfolios/${id}/positions/${ticker}`, { method: "DELETE" }),
  bulkUpdatePositions: (
    id: number,
    items: { ticker: string; quantity?: number; avg_price?: number }[],
  ) =>
    get<PositionsBulkResult>(`/portfolios/${id}/positions/bulk`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items }),
    }),
  portfolioPerformance: (id: number, period: string) =>
    get<Performance>(`/portfolios/${id}/performance?period=${period}`),
  portfolioComposition: (id: number) => get<Composition>(`/portfolios/${id}/composition`),
  portfolioRisk: (id: number, window = 252) =>
    get<RiskResponse>(`/portfolios/${id}/risk?window=${window}`),
  portfolioOptimize: (id: number, lookback = 504) =>
    get<PortfolioOptimization>(`/portfolios/${id}/optimize?lookback=${lookback}`),
  applyPortfolioOptimize: (id: number, lookback = 504) =>
    get<PortfolioSummary>(`/portfolios/${id}/optimize/apply?lookback=${lookback}`, {
      method: "POST",
    }),
  optimalPortfolio: (assets = 12, lookback = 504) =>
    get<OptimalPortfolio>(`/model-portfolios/optimal?assets=${assets}&lookback=${lookback}`),
  applyOptimalPortfolio: (body: {
    name: string;
    amount: number;
    assets: number;
    lookback: number;
  }) =>
    get<PortfolioSummary>("/model-portfolios/optimal/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  optimalBenchmark: () => get<PortfolioSummary>("/model-portfolios/optimal/benchmark"),
  syncOptimalBenchmark: () =>
    get<PortfolioSummary>("/model-portfolios/optimal/sync-benchmark", { method: "POST" }),
  snapshots: () => get<SnapshotSummary[]>("/model-portfolios/snapshots"),
  snapshot: (id: number) => get<SnapshotDetail>(`/model-portfolios/snapshots/${id}`),
  compareSnapshots: (a: number, b: number) =>
    get<SnapshotCompare>(`/model-portfolios/snapshots/compare?a=${a}&b=${b}`),
  createSnapshot: (body: { assets: number; lookback: number }) =>
    get<{ created: boolean; snapshot: SnapshotSummary }>("/model-portfolios/snapshots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  watchlists: () => get<WatchlistListItem[]>("/watchlists"),
  watchlist: (id: number) => get<Watchlist>(`/watchlists/${id}`),
  createWatchlist: (name: string) =>
    get<Watchlist>("/watchlists", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }),
  deleteWatchlist: (id: number) => fetch(`${BASE}/watchlists/${id}`, { method: "DELETE" }),
  addToWatchlist: (id: number, ticker: string, note?: string) =>
    get<Watchlist>(`/watchlists/${id}/items`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ticker, note: note ?? null }),
    }),
  removeFromWatchlist: (id: number, ticker: string) =>
    get<Watchlist>(`/watchlists/${id}/items/${ticker}`, { method: "DELETE" }),
  watchlistMovements: () => get<WatchlistMovements>("/watchlists/movements/recent"),
  dataStatus: () => get<DataStatusRow[]>("/data/status"),
  refresh: () => get<RefreshResponse>("/data/refresh", { method: "POST" }),
  refreshStatus: () => get<RefreshResponse>("/data/refresh/status"),
  refreshFull: () => get<RefreshResponse>("/data/refresh/full", { method: "POST" }),
  refreshFullStatus: () => get<RefreshResponse>("/data/refresh/full/status"),
  previewExternalImport: (url: string) =>
    get<PreviewImportResult>("/external-portfolios/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    }),
  importExternalPortfolios: (body: {
    url: string;
    source_name: string;
    reference_month: string;
    houses: { house: string; tickers: string[] }[];
  }) =>
    get<ExternalPortfolioItem[]>("/external-portfolios/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  externalPortfolios: () => get<ExternalPortfolioItem[]>("/external-portfolios"),
};

export { BASE as API_BASE };
