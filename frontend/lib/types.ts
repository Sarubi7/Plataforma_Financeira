// Contratos da API (espelham backend/app/schemas).

export type Confidence = "high" | "medium" | "low" | "unavailable";

export interface SourceRef {
  name: string;
  key: string;
  official: boolean;
  url?: string | null;
  terms_url?: string | null;
}

export interface DataEnvelope<T> {
  value: T | null;
  source: SourceRef;
  as_of: string | null;
  fetched_at: string | null;
  confidence: Confidence;
  stale: boolean;
  methodology_version?: string | null;
  note?: string | null;
}

export interface IndicatorOut {
  code: string;
  name: string;
  unit: string;
  category: string;
  change_pct: number | null;
  data: DataEnvelope<number>;
}

export interface OverviewCard extends IndicatorOut {
  spark: number[];
}

export interface PulseDatum {
  label: string;
  value: string;
  basis: string;
}

export interface MarketPulse {
  data: PulseDatum[];
  reading: string | null;
  methodology_version: string;
  rules_applied: string[];
  as_of: string | null;
  generated_from: string[];
}

export interface MarketBoard {
  brasil: IndicatorOut[];
  internacional: IndicatorOut[];
  commodities: IndicatorOut[];
}

export interface WhatChangedItem {
  code: string;
  name: string;
  unit: string;
  latest_value: number;
  previous_value: number;
  latest_date: string;
  previous_date: string;
  change_abs: number;
  change_pct: number | null;
  scope: string;
}

export interface Mover {
  ticker: string;
  name: string;
  sector: string | null;
  price: number | null;
  change_pct: number | null;
  volume: number | null;
  ref_date: string | null;
}

export interface Movers {
  period: string;
  as_of: string | null;
  gainers: Mover[];
  losers: Mover[];
  most_active: Mover[];
}

export interface MarketMapNode {
  ticker: string;
  name: string;
  sector: string | null;
  market_cap: number | null;
  change_pct: number | null;
  price: number | null;
}

export interface MarketMap {
  period: string;
  as_of: string | null;
  has_market_cap: boolean;
  nodes: MarketMapNode[];
}

export interface AssetRow {
  ticker: string;
  name: string;
  type: string;
  sector: string | null;
  universe_tier: number;
  price: number | null;
  change_pct: number | null;
  volume: number | null;
  market_cap: number | null;
  week52_high: number | null;
  week52_low: number | null;
  ref_date: string | null;
  fetched_at: string | null;
  source: SourceRef | null;
  stale: boolean;
}

export interface AssetList {
  total: number;
  count: number;
  items: AssetRow[];
}

export interface DataStatusRow {
  source_key: string;
  entity: string;
  last_run: string | null;
  last_success: string | null;
  status: string;
  rows_affected: number;
  error_text: string | null;
}

export interface RefreshResponse {
  triggered_by: string;
  started_at: string;
  finished_at: string;
  status: string;
  macro_ok: string[];
  macro_failed: Record<string, string>;
  index_ok: string[];
  index_failed: Record<string, string>;
  index_skipped: Record<string, string>;
  price_assets: number;
  price_quotes_updated: number;
  price_failed: string[];
  rows: number;
}
