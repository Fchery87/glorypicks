import { afterEach, describe, expect, it, vi } from 'vitest';
import { useStore } from '@/lib/store';
import { changeList } from '@/lib/watchlist';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { SignalCard } from '@/components/SignalCard';

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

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
    state.setCurrentPrice(120, 'deriv_synthetic');
    expect(useStore.getState().priceSource).toBe('deriv_synthetic');
    state.setDataSource('demo');
    state.setSignal({ symbol: 'AAPL', recommendation: 'Neutral', strength: 30, updated_at: '' });
    state.setCandles('15m', [{ t: 1, o: 120, c: 120, h: 120, l: 120, v: 0 }]);
    state.setSymbol('MSFT');
    expect(useStore.getState()).toMatchObject({
      symbol: 'MSFT',
      currentPrice: null,
      priceSource: null,
      signal: null,
      dataSource: null,
      candles: { '15m': [] },
    });
  });

  it('describes the hourly bias and 15-minute confirmation for Scalp', () => {
    const noop = () => {};
    const html = renderToStaticMarkup(
      createElement(SignalCard, {
        style: 'scalp',
        chooseStyle: noop,
        retry: noop,
        details: noop,
        viewPlan: noop,
      })
    );
    expect(html).toContain('1-hour bias');
    expect(html).toContain('15-minute confirmation');
    expect(html).not.toContain('Daily bias');
  });

  it('reports a truncated watchlist response without replacing the saved lists', async () => {
    vi.stubGlobal('localStorage', { getItem: () => 'test' });
    vi.stubGlobal('fetch', async () => new Response('{'));
    const before = useStore.getState().watchlists;
    await expect(changeList(undefined, { name: 'Test' })).resolves.toBe(false);
    expect(useStore.getState().watchlists).toBe(before);
  });

  it('notifies once when the same trigger reaches two subscriptions', async () => {
    const { notifyAlert } = await import('@/lib/realtime');
    const alert = {
      alert_id: 'a',
      symbol: 'MSFT',
      triggered_at: '2026-12-12T10:00:00Z',
      message: 'Crossed',
    };
    const before = useStore.getState().toasts.length;
    notifyAlert(alert);
    notifyAlert({ ...alert });
    notifyAlert({ ...alert, triggered_at: '2026-12-12T10:05:00Z' });
    expect(
      useStore
        .getState()
        .toasts.slice(before)
        .map((t) => t.message)
    ).toEqual(['MSFT: Crossed', 'MSFT: Crossed']);
  });

  it('waits for a slow response before scheduling another poll and stops on cleanup', async () => {
    const { pollMarket } = await import('@/lib/realtime');
    vi.useFakeTimers();
    let finish!: () => void;
    const pending = new Promise<void>((resolve) => {
      finish = resolve;
    });
    const load = vi.fn(async () => pending);
    const stop = pollMarket(load);
    await vi.advanceTimersByTimeAsync(90000);
    expect(load).toHaveBeenCalledTimes(1);
    finish();
    await vi.advanceTimersByTimeAsync(60000);
    expect(load).toHaveBeenCalledTimes(2);
    stop();
    await vi.advanceTimersByTimeAsync(60000);
    expect(load).toHaveBeenCalledTimes(2);
  });
});
