import type {
  AssetList,
  DataStatusRow,
  MarketBoard,
  MarketMap,
  MarketPulse,
  Movers,
  OverviewCard,
  RefreshResponse,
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
  dataStatus: () => get<DataStatusRow[]>("/data/status"),
  refresh: () => get<RefreshResponse>("/data/refresh", { method: "POST" }),
};

export { BASE as API_BASE };
