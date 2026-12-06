import { describe, expect, it } from 'vitest';
import { ASSET_CLASSES, type AssetClass } from '@/types';
import { buildRecentSymbolUrl, buildSymbolSearchUrl, mapSymbolSearchResponse } from '../symbolApi';

const ALL_CLASSES: AssetClass[] = [
  'stock',
  'crypto',
  'forex',
  'index',
  'commodity',
  'bond',
  'fixed_income',
  'etf',
  'derivative',
];

describe('symbol API helpers', () => {
  it('knows all nine shared asset classes', () => {
    expect(ALL_CLASSES).toEqual(ASSET_CLASSES);
  });

  it('builds encoded search URLs with optional asset class', () => {
    expect(buildSymbolSearchUrl('  apple inc ', 'stock', 'http://api.test/')).toBe(
      'http://api.test/symbols/search?q=apple+inc&asset_class=stock'
    );
    expect(buildSymbolSearchUrl('', 'all', 'http://api.test')).toBe(
      'http://api.test/symbols/search'
    );
  });

  it('encodes recent symbol paths', () => {
    expect(buildRecentSymbolUrl(' btc-usd ', 'http://api.test')).toBe(
      'http://api.test/symbols/recent/BTC-USD'
    );
  });

  it('maps backend metadata and ignores malformed entries', () => {
    expect(
      mapSymbolSearchResponse({
        results: [
          {
            symbol: 'AAPL',
            name: 'Apple',
            asset_class: 'stock',
            exchange: 'NASDAQ',
            has_live_data: true,
          },
          { name: 'Missing symbol' },
        ],
        recent: [{ symbol: 'BTC-USD', assetClass: 'crypto', currency: 'USD' }],
      })
    ).toEqual({
      results: [
        {
          symbol: 'AAPL',
          name: 'Apple',
          asset_class: 'stock',
          exchange: 'NASDAQ',
          has_live_data: true,
        },
      ],
      recent: [
        {
          symbol: 'BTC-USD',
          name: 'BTC-USD',
          asset_class: 'crypto',
          currency: 'USD',
          has_live_data: true,
        },
      ],
      trending: [],
    });
  });

  it('preserves an explicit listing-only flag', () => {
    const result = mapSymbolSearchResponse({
      results: [{ symbol: 'US10Y', name: 'US 10Y', asset_class: 'bond', has_live_data: false }],
    });
    expect(result.results[0]?.has_live_data).toBe(false);
  });
});
