import type { DataSource } from '@/types';

const LABELS: Record<DataSource, string> = {
  finnhub: 'Finnhub',
  alphavantage: 'Alpha Vantage',
  binance: 'Binance',
  demo: 'Demo data',
  deriv: 'Deriv',
  deriv_synthetic: 'Deriv synthetic data',
};

export function dataSourceLabel(source: DataSource): string {
  return LABELS[source];
}

/**
 * One source for the whole dashboard. Demo and Deriv synthetic both win so
 * generated data is never presented as a real market feed.
 */
export function summarizeDataSources(sources: readonly DataSource[]): DataSource | null {
  if (sources.length === 0) return null;
  if (sources.includes('demo')) return 'demo';
  if (sources.includes('deriv_synthetic')) return 'deriv_synthetic';
  return sources[0];
}
