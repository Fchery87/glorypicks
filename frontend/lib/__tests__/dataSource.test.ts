import { describe, expect, it } from 'vitest';

import { dataSourceLabel, summarizeDataSources } from '@/lib/dataSource';

describe('dataSourceLabel', () => {
  it('labels demo data plainly', () => {
    expect(dataSourceLabel('demo')).toBe('Demo data');
  });

  it('labels real providers by name', () => {
    expect(dataSourceLabel('alphavantage')).toBe('Alpha Vantage');
  });
});

describe('summarizeDataSources', () => {
  it('returns null when nothing loaded', () => {
    expect(summarizeDataSources([])).toBeNull();
  });

  it('reports demo if any interval is demo', () => {
    expect(summarizeDataSources(['finnhub', 'demo', 'finnhub'])).toBe('demo');
  });

  it('reports the first real provider otherwise', () => {
    expect(summarizeDataSources(['finnhub', 'alphavantage'])).toBe('finnhub');
  });
});
