"use client";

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

export function useRefresh() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.refresh,
    onSuccess: () => qc.invalidateQueries(),
  });
}
