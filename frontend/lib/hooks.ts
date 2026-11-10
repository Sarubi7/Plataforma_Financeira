"use client";

import { useEffect, useRef } from "react";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./api";

const STALE = 60_000; // 1 min

export const useOverview = () =>
  useQuery({ queryKey: ["overview"], queryFn: api.overview, staleTime: STALE });

export const usePulse = () =>
  useQuery({ queryKey: ["pulse"], queryFn: api.pulse, staleTime: STALE });

export const useBoard = () =>
  useQuery({ queryKey: ["board"], queryFn: api.board, staleTime: STALE });

export const useWhatChanged = () =>
  useQuery({ queryKey: ["what-changed"], queryFn: api.whatChanged, staleTime: STALE });

export const useMovers = (limit = 6) =>
  useQuery({ queryKey: ["movers", limit], queryFn: () => api.movers(limit), staleTime: STALE });

export const useMarketMap = () =>
  useQuery({ queryKey: ["market-map"], queryFn: api.marketMap, staleTime: STALE });

export const useDataStatus = () =>
  useQuery({ queryKey: ["data-status"], queryFn: api.dataStatus, staleTime: STALE });

export const useIndicatorHistory = (code: string, limit = 260) =>
  useQuery({
    queryKey: ["indicator-history", code, limit],
    queryFn: () => api.indicatorHistory(code, limit),
    staleTime: 5 * STALE,
  });

export const useAssets = (query = "") =>
  useQuery({ queryKey: ["assets", query], queryFn: () => api.assets(query), staleTime: STALE });

export const useCompanyOverview = (t: string) =>
  useQuery({ queryKey: ["company-overview", t], queryFn: () => api.companyOverview(t) });

export const useCompanyFundamentals = (t: string) =>
  useQuery({ queryKey: ["company-fundamentals", t], queryFn: () => api.companyFundamentals(t) });

export const useCompanyValuation = (t: string) =>
  useQuery({ queryKey: ["company-valuation", t], queryFn: () => api.companyValuation(t) });

export const useCompanyFairValue = (t: string) =>
  useQuery({
    queryKey: ["company-fair-value", t],
    queryFn: () => api.companyFairValue(t),
    retry: false,
  });

export const useCompanyFairValueDcf = (t: string) =>
  useMutation({ mutationFn: (body: Parameters<typeof api.companyFairValueDcf>[1]) => api.companyFairValueDcf(t, body) });

export const useCompanyConsensus = (t: string, enabled = true) =>
  useQuery({
    queryKey: ["company-consensus", t],
    queryFn: () => api.companyConsensus(t),
    retry: false,
    enabled: enabled && !!t,
  });

export const useConsensusRanking = (params: Parameters<typeof api.consensusRanking>[0]) =>
  useQuery({
    queryKey: ["consensus-ranking", params],
    queryFn: () => api.consensusRanking(params),
  });

export const useConsensusSummary = () =>
  useQuery({ queryKey: ["consensus-summary"], queryFn: api.consensusSummary, staleTime: STALE });

export const useOpportunityMatrix = (params: Parameters<typeof api.opportunityMatrix>[0]) =>
  useQuery({
    queryKey: ["opportunity-matrix", params],
    queryFn: () => api.opportunityMatrix(params),
  });

export const useCompanyScore = (t: string) =>
  useQuery({ queryKey: ["company-score", t], queryFn: () => api.companyScore(t), retry: false });

export const useCompanyHistory = (t: string) =>
  useQuery({ queryKey: ["company-history", t], queryFn: () => api.companyHistory(t), retry: false });

export const useTechnical = (t: string, period: string) =>
  useQuery({
    queryKey: ["technical", t, period],
    queryFn: () => api.technical(t, period),
    retry: false,
    staleTime: STALE,
  });

export const useScreener = (criteria: string, sort: string, order: string) =>
  useQuery({
    queryKey: ["screener", criteria, sort, order],
    queryFn: () => api.screener(criteria, sort, order),
    staleTime: STALE,
  });

export const useCompare = (a: string, b: string) =>
  useQuery({
    queryKey: ["compare", a, b],
    queryFn: () => api.compare(a, b),
    enabled: Boolean(a && b),
  });

export const usePortfolios = () =>
  useQuery({ queryKey: ["portfolios"], queryFn: api.portfolios });

export const usePortfolio = (id: number) =>
  useQuery({ queryKey: ["portfolio", id], queryFn: () => api.portfolio(id), enabled: id > 0 });

export function useDeletePortfolio() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.deletePortfolio(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["portfolios"] }),
  });
}

export const usePortfolioCompare = (ids: number[], window: number) =>
  useQuery({
    queryKey: ["portfolio-compare", ids, window],
    queryFn: () => api.comparePortfolios(ids, window),
    enabled: ids.length >= 2,
    retry: false,
    staleTime: STALE,
  });

export const usePortfolioDefault = () =>
  useQuery({ queryKey: ["portfolio-default"], queryFn: api.portfolioDefault, retry: false });

export const usePortfolioPerformance = (id: number, period: string) =>
  useQuery({
    queryKey: ["portfolio-perf", id, period],
    queryFn: () => api.portfolioPerformance(id, period),
    enabled: id > 0,
  });

export const usePortfolioComposition = (id: number) =>
  useQuery({
    queryKey: ["portfolio-comp", id],
    queryFn: () => api.portfolioComposition(id),
    enabled: id > 0,
  });

export const usePortfolioRisk = (id: number, window: number) =>
  useQuery({
    queryKey: ["portfolio-risk", id, window],
    queryFn: () => api.portfolioRisk(id, window),
    enabled: id > 0,
  });

export const usePortfolioOptimizePreview = (id: number, enabled: boolean) =>
  useQuery({
    queryKey: ["portfolio-optimize", id],
    queryFn: () => api.portfolioOptimize(id),
    enabled: enabled && id > 0,
    retry: false,
  });

export function useApplyPortfolioOptimize(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.applyPortfolioOptimize(id),
    onSuccess: () =>
      qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0]).startsWith("portfolio") }),
  });
}

export function usePositionMutation(portfolioId: number) {
  const qc = useQueryClient();
  const invalidate = () =>
    qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0]).startsWith("portfolio") });
  return {
    upsert: useMutation({
      mutationFn: (b: { ticker: string; quantity: number; avg_price?: number | null }) =>
        api.upsertPosition(portfolioId, b),
      onSuccess: invalidate,
    }),
    remove: useMutation({
      mutationFn: (ticker: string) => api.deletePosition(portfolioId, ticker),
      onSuccess: invalidate,
    }),
  };
}

/** Atualiza preço médio (e opcionalmente quantidade) de várias posições já
 * existentes na carteira de uma vez — para preencher o custo de compra sem
 * precisar editar ativo por ativo. */
export function useBulkUpdatePositions(portfolioId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (items: { ticker: string; quantity?: number; avg_price?: number }[]) =>
      api.bulkUpdatePositions(portfolioId, items),
    onSuccess: () =>
      qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0]).startsWith("portfolio") }),
  });
}

/** Cria uma carteira e adiciona, nela, os ativos marcados em Consenso/Oportunidades
 * (1 cota cada, preço médio = preço atual quando disponível — o usuário ajusta depois). */
export function useCreatePortfolioFromSelection() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (v: { name: string; items: { ticker: string; price: number | null }[] }) => {
      const p = await api.createPortfolio(v.name);
      for (const it of v.items) {
        await api.upsertPosition(p.id, { ticker: it.ticker, quantity: 1, avg_price: it.price ?? undefined });
      }
      return p;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["portfolios"] }),
  });
}

/** Adiciona os ativos marcados (1 cota cada) a uma carteira já existente. Se o ativo já
 * estiver na carteira, soma a quantidade e recalcula o preço médio pelo custo real
 * (quantidade e preço médio atuais + a cota nova, pelo preço de mercado informado). */
export function useAddSelectionToPortfolio() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (v: {
      portfolioId: number;
      items: { ticker: string; price: number | null }[];
    }) => {
      const current = await api.portfolio(v.portfolioId);
      const byTicker = new Map(current.positions.map((p) => [p.ticker, p]));
      for (const it of v.items) {
        const existing = byTicker.get(it.ticker);
        if (existing) {
          const addQty = 1;
          const newQty = existing.quantity + addQty;
          const newAvgPrice =
            existing.avg_price != null && it.price != null
              ? (existing.quantity * existing.avg_price + addQty * it.price) / newQty
              : existing.avg_price ?? it.price ?? null;
          await api.upsertPosition(v.portfolioId, {
            ticker: it.ticker,
            quantity: newQty,
            avg_price: newAvgPrice,
          });
        } else {
          await api.upsertPosition(v.portfolioId, {
            ticker: it.ticker,
            quantity: 1,
            avg_price: it.price ?? undefined,
          });
        }
      }
      return current;
    },
    onSuccess: (_data, v) => {
      qc.invalidateQueries({ queryKey: ["portfolios"] });
      qc.invalidateQueries({ queryKey: ["portfolio", v.portfolioId] });
    },
  });
}

export const useOptimalPortfolio = (assets: number, lookback: number) =>
  useQuery({
    queryKey: ["optimal-portfolio", assets, lookback],
    queryFn: () => api.optimalPortfolio(assets, lookback),
    staleTime: 5 * STALE,
    retry: false,
  });

export const useOptimalBenchmark = () =>
  useQuery({
    queryKey: ["optimal-benchmark"],
    queryFn: api.optimalBenchmark,
    retry: false,
  });

export function useSyncOptimalBenchmark() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.syncOptimalBenchmark,
    onSuccess: (data) => {
      qc.setQueryData(["optimal-benchmark"], data);
      qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0]).startsWith("portfolio") });
    },
  });
}

export const useSnapshots = () =>
  useQuery({ queryKey: ["snapshots"], queryFn: api.snapshots, staleTime: STALE });

export const useSnapshot = (id: number | null) =>
  useQuery({
    queryKey: ["snapshot", id],
    queryFn: () => api.snapshot(id as number),
    enabled: id != null,
    staleTime: 5 * STALE,
  });

export const useSnapshotCompare = (a: number | null, b: number | null) =>
  useQuery({
    queryKey: ["snapshot-compare", a, b],
    queryFn: () => api.compareSnapshots(a as number, b as number),
    enabled: a != null && b != null && a !== b,
    staleTime: 5 * STALE,
  });

export function useCreateSnapshot() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.createSnapshot,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["snapshots"] }),
  });
}

export const useWatchlists = () =>
  useQuery({ queryKey: ["watchlists"], queryFn: api.watchlists });

export const useWatchlist = (id: number) =>
  useQuery({ queryKey: ["watchlist", id], queryFn: () => api.watchlist(id), enabled: id > 0 });

export const useWatchlistMovements = () =>
  useQuery({ queryKey: ["watchlist-movements"], queryFn: api.watchlistMovements });

export function useWatchlistMutations() {
  const qc = useQueryClient();
  const invalidate = () =>
    qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0]).startsWith("watchlist") });
  return {
    create: useMutation({ mutationFn: (name: string) => api.createWatchlist(name), onSuccess: invalidate }),
    remove: useMutation({ mutationFn: (id: number) => api.deleteWatchlist(id), onSuccess: invalidate }),
    add: useMutation({
      mutationFn: (v: { id: number; ticker: string; note?: string }) =>
        api.addToWatchlist(v.id, v.ticker, v.note),
      onSuccess: invalidate,
    }),
    removeItem: useMutation({
      mutationFn: (v: { id: number; ticker: string }) => api.removeFromWatchlist(v.id, v.ticker),
      onSuccess: invalidate,
    }),
  };
}

/** Dispara o refresh (background no backend) e acompanha até terminar. */
export function useRefresh() {
  const qc = useQueryClient();
  const trigger = useMutation({
    mutationFn: api.refresh,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["refresh-status"] }),
  });
  const status = useQuery({
    queryKey: ["refresh-status"],
    queryFn: api.refreshStatus,
    refetchInterval: (q) => (q.state.data?.running || trigger.isPending ? 3000 : false),
  });

  // quando a atualização termina, revalida tudo uma vez
  const running = trigger.isPending || Boolean(status.data?.running);
  const wasRunning = useRef(false);
  useEffect(() => {
    if (wasRunning.current && !running) qc.invalidateQueries();
    wasRunning.current = running;
  }, [running, qc]);

  return {
    start: () => trigger.mutate(),
    running,
    detail: trigger.data?.detail,
  };
}

/** Dispara a atualização completa (universo, fundamentos, CVM, valor justo,
 * consenso, DY de BDR/ETF...) — bem mais lenta que useRefresh (~25-35 min),
 * por isso o intervalo de verificação é mais espaçado. */
export function useFullRefresh() {
  const qc = useQueryClient();
  const trigger = useMutation({
    mutationFn: api.refreshFull,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["full-refresh-status"] }),
  });
  const status = useQuery({
    queryKey: ["full-refresh-status"],
    queryFn: api.refreshFullStatus,
    refetchInterval: (q) => (q.state.data?.running || trigger.isPending ? 10_000 : false),
  });

  const running = trigger.isPending || Boolean(status.data?.running);
  const wasRunning = useRef(false);
  useEffect(() => {
    if (wasRunning.current && !running) qc.invalidateQueries();
    wasRunning.current = running;
  }, [running, qc]);

  return {
    start: () => trigger.mutate(),
    running,
    detail: trigger.data?.detail,
  };
}

export const useExternalPortfolios = () =>
  useQuery({ queryKey: ["external-portfolios"], queryFn: api.externalPortfolios });

export const usePreviewExternalImport = () =>
  useMutation({ mutationFn: api.previewExternalImport });

export function useImportExternalPortfolios() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.importExternalPortfolios,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["external-portfolios"] });
      qc.invalidateQueries({ queryKey: ["portfolios"] });
    },
  });
}
