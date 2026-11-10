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
  pl: number | null;
  pvp: number | null;
  ev_ebitda: number | null;
  dividend_yield: number | null;
  roe: number | null;
  roic: number | null;
  net_margin: number | null;
  net_debt_ebitda: number | null;
  revenue_cagr_5y: number | null;
  fundamental_score: number | null;
  fundamentals_source: string | null;
  fundamentals_as_of: string | null;
  consolidated_fair_value: number | null;
  margin_of_safety_pct: number | null;
  margin_of_safety_band: string | null;
}

export interface AssetList {
  total: number;
  count: number;
  items: AssetRow[];
}

export interface MetricValue {
  key: string;
  label: string;
  value: number | null;
  unit: "pct" | "ratio" | "x" | "currency" | "shares" | "price";
}

export interface MetricGroup {
  title: string;
  metrics: MetricValue[];
}

export interface FundamentalsResponse {
  ticker: string;
  name: string;
  sector: string | null;
  source: SourceRef;
  as_of: string | null;
  fetched_at: string | null;
  confidence: string;
  methodology_version: string | null;
  is_internal: boolean;
  note: string | null;
  groups: MetricGroup[];
}

export interface ValuationResponse {
  ticker: string;
  source: SourceRef;
  as_of: string | null;
  fetched_at: string | null;
  multiples: MetricValue[];
  note: string | null;
}

export interface DcfScenarios {
  bear: number | null;
  base: number | null;
  bull: number | null;
}

export interface MultiplesFairValue {
  pl: number | null;
  pvp: number | null;
  ev_ebitda: number | null;
}

export interface FairValueResponse {
  ticker: string;
  as_of: string;
  sector_class: "non_financial" | "financial";
  price: number | null;
  graham_fair_value: number | null;
  owner_earnings: number | null;
  owner_earnings_yield: number | null;
  wacc: number | null;
  terminal_growth: number | null;
  dcf: DcfScenarios;
  reverse_dcf_implied_growth: number | null;
  multiples: MultiplesFairValue;
  consolidated_fair_value: number | null;
  margin_of_safety_pct: number | null;
  margin_of_safety_band: string | null;
  confidence: string;
  methodology_version: string | null;
  source: SourceRef;
  notes: string[];
  inputs: Record<string, unknown>;
}

export interface DcfAssumptions {
  growth_bear?: number;
  growth_base?: number;
  growth_bull?: number;
  terminal_growth?: number;
  projection_years?: number;
}

export interface DcfResponse {
  ticker: string;
  price: number | null;
  wacc: number | null;
  terminal_growth: number | null;
  projection_years: number;
  growth_scenarios: Record<string, number>;
  dcf: DcfScenarios;
  margin_of_safety_base_pct: number | null;
  margin_of_safety_base_band: string | null;
  note: string;
}

export interface SnapshotBand {
  label: string;
  rating: string;
  basis: string[];
}

export interface CompanyOverview {
  ticker: string;
  name: string;
  sector: string | null;
  subsector: string | null;
  price: number | null;
  change_pct: number | null;
  market_cap: number | null;
  week52_high: number | null;
  week52_low: number | null;
  price_source: SourceRef | null;
  price_as_of: string | null;
  key_metrics: MetricValue[];
  snapshot: SnapshotBand[];
  fundamentals_source: SourceRef | null;
  fundamentals_as_of: string | null;
}

export interface ScoreComponent {
  pillar: string;
  weight: number;
  raw: number | null;
  normalized: number | null;
  inputs: Record<string, number | null>;
}

export interface ScoreResponse {
  ticker: string;
  score: number | null;
  band: string;
  methodology_version: string;
  components: ScoreComponent[];
  note: string | null;
}

export interface ScreenerCriterion {
  metric: string;
  op: string;
  value: number;
}

export interface ScreenerResult {
  total_universe: number;
  with_data: number;
  matched: number;
  criteria: ScreenerCriterion[];
  items: AssetRow[];
}

export interface CompareCell {
  key: string;
  label: string;
  unit: string;
  a: number | null;
  b: number | null;
  better: "a" | "b" | null;
}

export interface CompareResponse {
  a: AssetRow;
  b: AssetRow;
  rows: CompareCell[];
}

export interface FinancialPeriod {
  fiscal_year: number;
  fiscal_period: string;
  period_end: string;
  is_consolidated: boolean;
  revenue: number | null;
  gross_profit: number | null;
  ebit: number | null;
  ebitda: number | null;
  net_income: number | null;
  equity: number | null;
  gross_debt: number | null;
  net_debt: number | null;
  total_assets: number | null;
}

export interface FinancialHistory {
  ticker: string;
  name: string;
  source: SourceRef;
  methodology_version: string | null;
  periods: FinancialPeriod[];
  note: string | null;
}

export interface TechnicalPoint {
  d: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number;
  volume: number | null;
  sma20: number | null;
  sma50: number | null;
  sma200: number | null;
  ema20: number | null;
  rsi: number | null;
  macd: number | null;
  macd_signal: number | null;
  macd_hist: number | null;
  bb_upper: number | null;
  bb_mid: number | null;
  bb_lower: number | null;
}

export interface TechnicalReading {
  trend: string;
  rsi_value: number | null;
  rsi_zone: string;
  macd_state: string;
  price_vs_sma: Record<string, string>;
  insight: string;
  rules: string[];
  methodology_version: string;
}

export interface TechnicalResponse {
  ticker: string;
  name: string;
  range: string;
  source: SourceRef;
  as_of: string | null;
  available_ranges: string[];
  points: TechnicalPoint[];
  reading: TechnicalReading;
}

export interface PriceBar {
  d: string;
  o: number | null;
  h: number | null;
  low: number | null;
  c: number | null;
  ac: number | null;
  v: number | null;
}

export interface PriceSeries {
  ticker: string;
  name: string;
  range: string;
  source: SourceRef;
  as_of: string | null;
  bars: PriceBar[];
}

export interface Position {
  ticker: string;
  name: string;
  sector: string | null;
  quantity: number;
  avg_price: number | null;
  price: number | null;
  ref_date: string | null;
  value: number | null;
  cost: number | null;
  result_abs: number | null;
  result_pct: number | null;
  weight: number | null;
}

export interface PortfolioSummary {
  id: number;
  name: string;
  is_default: boolean;
  is_model_benchmark: boolean;
  is_external_reference: boolean;
  total_value: number;
  total_cost: number | null;
  result_abs: number | null;
  result_pct: number | null;
  n_assets: number;
  n_priced: number;
  as_of: string | null;
  positions: Position[];
}

export interface PositionsBulkResult {
  updated: number;
  not_found: string[];
  portfolio: PortfolioSummary;
}

export interface PortfolioListItem {
  id: number;
  name: string;
  is_default: boolean;
  is_model_benchmark: boolean;
  is_external_reference: boolean;
  n_assets: number;
  total_value: number;
  result_pct: number | null;
}

export interface OptimizedHolding {
  ticker: string;
  name: string;
  price: number | null;
  current_quantity: number;
  current_value: number | null;
  current_weight_pct: number | null;
  target_weight_pct: number | null;
  target_quantity: number | null;
  target_value: number | null;
  included: boolean;
  exclude_reason: string | null;
}

export interface PortfolioOptimization {
  data_ok: boolean;
  note: string | null;
  n_assets: number;
  n_included: number;
  lookback_days: number;
  as_of: string | null;
  capital_considered: number;
  weight_cap_pct: number;
  risk_free_annual_pct: number | null;
  current_return_pct: number | null;
  current_volatility_pct: number | null;
  current_sharpe: number | null;
  optimized_return_pct: number | null;
  optimized_volatility_pct: number | null;
  optimized_sharpe: number | null;
  avg_correlation: number | null;
  holdings: OptimizedHolding[];
  methodology: string;
}

export interface PerfPoint {
  date: string;
  portfolio: number;
  ibov: number | null;
  cdi: number | null;
}

export interface Performance {
  period: string;
  start: string | null;
  points: PerfPoint[];
  methodology: string | null;
  note: string | null;
}

export interface CompositionSlice {
  label: string;
  value: number;
  weight: number;
}

export interface Composition {
  by_asset: CompositionSlice[];
  by_sector: CompositionSlice[];
}

export interface RiskAlert {
  severity: string;
  title: string;
  detail: string;
}

export interface NamedComponent {
  name: string;
  weight: number;
  value: number;
}

export interface WatchlistItem {
  ticker: string;
  name: string;
  sector: string | null;
  note: string | null;
  added_at: string;
  price: number | null;
  change_day_pct: number | null;
  change_week_pct: number | null;
  change_month_pct: number | null;
  pl: number | null;
  dividend_yield: number | null;
  fundamental_score: number | null;
  ref_date: string | null;
}

export interface Watchlist {
  id: number;
  name: string;
  n_items: number;
  items: WatchlistItem[];
}

export interface WatchlistListItem {
  id: number;
  name: string;
  n_items: number;
}

export interface WatchlistMovement {
  ticker: string;
  name: string;
  watchlist: string;
  change_week_pct: number;
  price: number | null;
}

export interface WatchlistMovements {
  threshold_pct: number;
  movements: WatchlistMovement[];
}

export interface RiskResponse {
  window_days: number;
  as_of: string | null;
  n_assets: number;
  n_analyzed: number;
  data_sufficient: boolean;
  methodology_version: string;
  note: string | null;
  volatility_annual_pct: number | null;
  return_annual_pct: number | null;
  risk_free_annual_pct: number | null;
  risk_free_label: string;
  sharpe: number | null;
  beta: number | null;
  max_drawdown_pct: number | null;
  drawdown_peak: string | null;
  drawdown_trough: string | null;
  drawdown_recovered: boolean;
  underwater: { date: string; dd: number }[];
  concentration: {
    top1: number;
    top3: number;
    top5: number;
    hhi: number;
    by_sector: { sector: string; weight: number }[];
  } | null;
  correlation: {
    tickers: string[];
    matrix: number[][];
    high_pairs: { a: string; b: string; rho: number }[];
    avg: number | null;
  } | null;
  diversification: { score: number; components: NamedComponent[] } | null;
  risk_score: { value: number; band: string; components: NamedComponent[] } | null;
  contributions: { ticker: string; weight: number; risk_contribution: number }[];
  alerts: RiskAlert[];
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
  status: string; // STARTED | RUNNING
  detail: string;
  running: boolean;
}

// --- Carteira Quantitativa Ótima (Fase 7) ---
export interface OptimalHolding {
  ticker: string;
  name: string;
  sector: string | null;
  weight_pct: number;
  fundamental_score: number | null;
  expected_return_pct: number;
  risk_contribution_pct: number;
  price: number | null;
}

export interface OptimalComparison {
  label: string;
  return_pct: number;
  volatility_pct: number;
  sharpe: number;
}

export interface OptimalPortfolio {
  method: string;
  lookback_days: number;
  as_of: string | null;
  risk_free_annual_pct: number;
  n_pool: number;
  n_holdings: number;
  data_ok: boolean;
  note: string | null;
  methodology_version: string;
  holdings: OptimalHolding[];
  sector_weights: { sector: string; weight_pct: number }[];
  expected_return_pct: number;
  expected_volatility_pct: number;
  expected_sharpe: number;
  avg_correlation: number | null;
  comparison: OptimalComparison[];
  frontier: { volatility_pct: number; return_pct: number }[];
}

// --- Histórico da Carteira Quantitativa (snapshots imutáveis) ---
export interface AssetReturn {
  ticker: string;
  weight_pct: number;
  return_pct: number;
}

/** Desempenho HIPOTÉTICO (compra e segura, pesos do snapshot) desde a data. */
export interface SnapshotPerformance {
  days_elapsed: number;
  end_date: string | null;
  return_pct: number | null;
  ibov_pct: number | null;
  cdi_pct: number | null;
  excess_vs_ibov_pp: number | null;
  excess_vs_cdi_pp: number | null;
  coverage_pct: number;
  by_asset: AssetReturn[];
}

export interface SnapshotSummary {
  id: number;
  created_at: string;
  as_of: string;
  trigger: "MANUAL" | "AUTO" | string;
  target_count: number;
  lookback_days: number;
  n_holdings: number;
  methodology_version: string;
  expected_return_pct: number;
  expected_volatility_pct: number;
  expected_sharpe: number;
  top_holdings: string[];
  performance: SnapshotPerformance;
}

export interface SnapshotDetail extends SnapshotSummary {
  portfolio: OptimalPortfolio;
}

export interface SnapshotCompare {
  a: SnapshotSummary;
  b: SnapshotSummary;
  entered: { ticker: string; weight_pct: number }[];
  exited: { ticker: string; weight_pct: number }[];
  changed: { ticker: string; from_pct: number; to_pct: number; delta_pp: number }[];
  turnover_pct: number;
  delta: {
    expected_return_pct: number | null;
    expected_volatility_pct: number | null;
    expected_sharpe: number | null;
    n_holdings: number;
  };
  same_methodology: boolean;
}

// --- Comparação de carteiras do usuário ---
export interface CompareItem {
  id: number;
  name: string;
  n_assets: number;
  total_value: number;
  result_pct: number | null;
  data_sufficient: boolean;
  note: string | null;
  window_days: number | null;
  as_of: string | null;
  volatility_annual_pct: number | null;
  return_annual_pct: number | null;
  risk_free_annual_pct: number | null;
  sharpe: number | null;
  beta: number | null;
  max_drawdown_pct: number | null;
  top3_concentration_pct: number | null;
  hhi: number | null;
  n_sectors: number | null;
  avg_correlation: number | null;
  diversification_score: number | null;
  risk_score: number | null;
  risk_band: string | null;
  period_return_pct: number | null;
  top_holdings: { ticker: string; weight_pct: number }[];
}

export interface PortfolioCompare {
  window: number;
  period: string;
  common_start: string | null;
  as_of: string | null;
  windows_differ: boolean;
  items: CompareItem[];
  benchmarks: { ibov_pct: number | null; cdi_pct: number | null };
  /** [{date, p<id>: base 100, ibov, cdi}] */
  series: ({ date: string } & Record<string, number | string>)[];
  correlation: { ids: number[]; matrix: number[][] };
  overlap: { ids: number[]; matrix: number[][] };
  methodology: string;
}

// --- carteiras recomendadas externas (importação de agregadores) ------------
export interface ParsedHouse {
  house: string;
  tickers: string[];
}

export interface PreviewImportResult {
  title: string;
  source_name: string;
  url: string;
  paragraphs_scanned: number;
  houses: ParsedHouse[];
  note: string;
}

export interface ExternalPortfolioItem {
  id: number;
  portfolio_id: number;
  house: string;
  source_name: string;
  source_url: string;
  reference_month: string;
  fetched_at: string;
  portfolio_name: string;
  n_assets: number;
}

// --- consenso de mercado (preço-alvo e recomendações de analistas) ----------
export interface RecommendationCounts {
  period: string;
  strong_buy: number;
  buy: number;
  hold: number;
  sell: number;
  strong_sell: number;
  total: number;
  distribution_pct: Record<string, number>;
}

export interface ConsensusResponse {
  ticker: string;
  as_of: string;
  price: number | null;
  target_mean: number | null;
  target_median: number | null;
  target_high: number | null;
  target_low: number | null;
  n_analysts: number | null;
  recommendation_mean: number | null;
  recommendation_label: string | null;
  discount_vs_mean_pct: number | null;
  discount_vs_median_pct: number | null;
  discount_vs_high_pct: number | null;
  discount_vs_low_pct: number | null;
  discount_band: string | null;
  relative_range_pct: number | null;
  mean_median_gap_pct: number | null;
  reliability: string;
  reliability_reasons: string[];
  current_distribution: RecommendationCounts | null;
  trend: RecommendationCounts[];
  methodology_version: string | null;
  source: SourceRef;
  notes: string[];
}

export interface ConsensusRankingItem {
  ticker: string;
  name: string;
  sector: string | null;
  price: number | null;
  target_mean: number | null;
  target_median: number | null;
  discount_vs_mean_pct: number | null;
  discount_vs_median_pct: number | null;
  discount_band: string | null;
  n_analysts: number | null;
  recommendation_label: string | null;
  reliability: string;
  fundamental_score: number | null;
  market_cap: number | null;
  as_of: string;
}

export interface ConsensusRanking {
  total: number;
  items: ConsensusRankingItem[];
  note: string;
}

export interface ConsensusSummary {
  n_assets: number;
  n_discount_above_20: number;
  n_discount_above_40: number;
  avg_potential_pct: number | null;
  n_positive_consensus: number;
  n_high_reliability: number;
  as_of: string | null;
}

// --- matriz de oportunidades (valuation + consenso + carteiras + fundamentos)
export interface PortfolioHoldingRef {
  portfolio_id: number;
  portfolio_name: string;
  kind: "minha_carteira" | "modelo" | "consultor";
  weight_pct: number;
}

export interface OpportunityRow {
  ticker: string;
  name: string;
  sector: string | null;
  price: number | null;
  margin_of_safety_pct: number | null;
  margin_of_safety_band: string | null;
  discount_vs_median_pct: number | null;
  discount_band: string | null;
  recommendation_label: string | null;
  n_analysts: number | null;
  reliability: string | null;
  fundamental_score: number | null;
  holdings: PortfolioHoldingRef[];
  n_portfolios: number;
  held_by_own: boolean;
  held_by_model: boolean;
  n_consultant_holdings: number;
  classification: string;
  classification_reasons: string[];
}

export interface OpportunityMatrix {
  total: number;
  items: OpportunityRow[];
  note: string;
}
