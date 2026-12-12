import { useEffect, useState } from 'react';
import { useStore } from '@/lib/store';
import { getTierLimits } from '@/lib/journalApi';
import { fetchICTMap } from '@/lib/ict-map';
import { summarizeDataSources } from '@/lib/dataSource';
import { pollMarket } from '@/lib/realtime';
import { useWebSocket } from './useWebSocket';
import type { Candle, DataSource, Interval, Signal } from '@/types';

export type Style = 'swing' | 'scalp';
const styleKey = 'glorypicks-signal-style';
const api = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export async function marketRequest<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`${api}/${path}`, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(
      typeof body.detail === 'string' ? body.detail : `Market data unavailable (${response.status})`
    );
  }
  return response.json();
}
export function getBars(symbol: string, interval: Interval, signal: AbortSignal, limit = 200) {
  return marketRequest<{ candles: Candle[]; source: DataSource }>(
    `data?symbol=${encodeURIComponent(symbol)}&interval=${interval}&limit=${limit}`,
    signal
  );
}
export function getSignal(symbol: string, style: Style, signal: AbortSignal) {
  return marketRequest<Signal>(
    `signal?symbol=${encodeURIComponent(symbol)}&style=${style}`,
    signal
  );
}

export function useTerminal() {
  const symbol = useStore((s) => s.symbol);
  const charts = useStore((s) => s.charts);
  const interval = charts[0].interval;
  const latestBar = useStore((s) => {
    const bars = s.candles[interval];
    return bars[bars.length - 1]?.t;
  });
  const minRiskReward = useStore((s) => s.tradePlanPreferences.minRiskReward);
  const [style, setStyle] = useState<Style>('swing');
  const [isPremium, setPremium] = useState(false);
  const [revision, refresh] = useState(0);
  const {
    setCandles,
    setSignal,
    setDataSource,
    setDataError,
    setSignalError,
    setIsLoadingData,
    setIsLoadingSignal,
    setICTMap,
    setICTMapError,
    setIsLoadingICTMap,
  } = useStore.getState();
  useWebSocket(symbol, style);
  function chooseStyle(value: Style) {
    if (value === style) return;
    setSignal(null);
    setStyle(value);
    try {
      localStorage.setItem(styleKey, value);
    } catch {
      /* Storage is optional. */
    }
  }
  useEffect(() => {
    try {
      if (localStorage.getItem(styleKey) === 'scalp') setStyle('scalp');
    } catch {
      /* Keep Swing. */
    }
    let active = true;
    getTierLimits()
      .then((t) => {
        if (active) setPremium(t.is_premium);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const intervals = [...new Set(charts.map((c) => c.interval))];
    setIsLoadingData(true);
    setDataError(null);
    Promise.allSettled(intervals.map((i) => getBars(symbol, i, controller.signal))).then(
      (results) => {
        if (controller.signal.aborted) return;
        const sources: DataSource[] = [];
        results.forEach((result, i) => {
          if (result.status === 'fulfilled') {
            setCandles(intervals[i], result.value.candles);
            sources.push(result.value.source);
          } else {
            setCandles(intervals[i], []);
            setDataError(result.reason?.message ?? 'Unable to load prices.');
          }
        });
        setDataSource(summarizeDataSources(sources));
        setIsLoadingData(false);
      }
    );
    return () => controller.abort();
  }, [symbol, charts, revision, setIsLoadingData, setDataError, setCandles, setDataSource]);

  useEffect(() => {
    setIsLoadingSignal(true);
    setSignalError(null);
    return pollMarket(async (signal) => {
      const previous = useStore.getState().signal;
      try {
        const data = await getSignal(symbol, style, signal);
        if (!signal.aborted && previous === useStore.getState().signal) {
          setSignal(data);
          setSignalError(null);
        }
      } catch (error) {
        if (!signal.aborted && previous === useStore.getState().signal) {
          setSignal(null);
          setSignalError(error instanceof Error ? error.message : 'Unable to load signal.');
        }
      } finally {
        if (!signal.aborted) setIsLoadingSignal(false);
      }
    }, style === 'scalp'); // Swing is pushed by the stream.
  }, [symbol, style, revision, setSignal, setSignalError, setIsLoadingSignal]);

  useEffect(() => {
    return pollMarket(async (signal) => {
      setIsLoadingICTMap(true);
      setICTMapError(null);
      setICTMap(null);
      try {
        const map = await fetchICTMap(
          { symbol, interval, minRiskReward },
          {
            signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
          }
        );
        if (!signal.aborted) setICTMap(map);
      } catch {
        if (!signal.aborted)
          setICTMapError('Could not refresh the ICT map. Trade plan unavailable.');
      } finally {
        if (!signal.aborted) setIsLoadingICTMap(false);
      }
    });
  }, [
    symbol,
    interval,
    latestBar,
    minRiskReward,
    revision,
    setIsLoadingICTMap,
    setICTMapError,
    setICTMap,
  ]);
  return { symbol, style, chooseStyle, interval, isPremium, retry: () => refresh((n) => n + 1) };
}
