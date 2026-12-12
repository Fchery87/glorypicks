import { describe, expect, it } from 'vitest';
import { useStore } from '@/lib/store';

describe('Ledger workspace', () => {
  it('starts on paper and preserves chart preferences when switching themes', () => {
    const { setPreferences, preferences } = useStore.getState();
    expect(preferences.display.theme).toBe('light');
    setPreferences({ display: { chartShowGrid: false, theme: 'system' } });
    setPreferences({ display: { theme: 'dark' } });
    expect(useStore.getState().preferences.display).toMatchObject({
      chartShowGrid: false,
      theme: 'dark',
    });
  });

  it('does not present the previous instrument’s quote or analysis under a new symbol', () => {
    const state = useStore.getState();
    state.setCurrentPrice(120);
    state.setDataSource('demo');
    state.setSignal({ symbol: 'AAPL', recommendation: 'Neutral', strength: 30, updated_at: '' });
    state.setCandles('15m', [{ t: 1, o: 120, c: 120, h: 120, l: 120, v: 0 }]);
    state.setSymbol('MSFT');
    expect(useStore.getState()).toMatchObject({
      symbol: 'MSFT',
      currentPrice: null,
      signal: null,
      dataSource: null,
      candles: { '15m': [] },
    });
  });
});
