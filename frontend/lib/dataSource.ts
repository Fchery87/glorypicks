import type { DataSource } from '@/types';

const LABELS: Record<DataSource, string> = {
  finnhub: 'Finnhub',
  alphavantage: 'Alpha Vantage',
  binance: 'Binance',
  demo: 'Demo data',
};

export function dataSourceLabel(source: DataSource): string {
  return LABELS[source];
}

/** One source for the whole dashboard. Demo wins so synthetic data is never hidden. */
export function summarizeDataSources(sources: readonly DataSource[]): DataSource | null {
  if (sources.length === 0) return null;
  if (sources.includes('demo')) return 'demo';
  return sources[0];
}
