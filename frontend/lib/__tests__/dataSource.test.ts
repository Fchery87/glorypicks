import { describe, expect, it } from 'vitest';

import { dataSourceLabel, summarizeDataSources } from '@/lib/dataSource';

describe('dataSourceLabel', () => {
  it('labels demo data plainly', () => {
    expect(dataSourceLabel('demo')).toBe('Demo data');
  });

  it('labels real providers by name', () => {
    expect(dataSourceLabel('alphavantage')).toBe('Alpha Vantage');
  });

  it('labels Deriv real and synthetic sources distinctly', () => {
    expect(dataSourceLabel('deriv')).toBe('Deriv');
    expect(dataSourceLabel('deriv_synthetic')).toBe('Deriv synthetic data');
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

  it('keeps synthetic Deriv visible when intervals are mixed', () => {
    expect(summarizeDataSources(['finnhub', 'deriv_synthetic'])).toBe('deriv_synthetic');
  });
});
