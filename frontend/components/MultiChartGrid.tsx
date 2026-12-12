'use client';

import { useEffect, useRef, useState } from 'react';
import {
  ChartCandlestick,
  ChartNoAxesCombined,
  Layers,
  Maximize,
  Minimize,
  PanelsLeftBottom,
} from 'lucide-react';
import { useStore, type ChartLayout } from '@/lib/store';
import { LightweightChart } from './LightweightChart';
import type { Interval, ICTAnnotation } from '@/types';

const intervals: Interval[] = ['1m', '5m', '15m', '30m', '1h', '2h', '4h', '1d'];
const empty: ICTAnnotation[] = [];

export function MultiChartGrid({
  isPremium,
  annotations,
  retry,
}: {
  isPremium: boolean;
  annotations: ICTAnnotation[];
  retry: () => void;
}) {
  const { setChartInterval, setChartLayout, setTimeframe } = useStore.getState();
  const symbol = useStore((s) => s.symbol);
  const charts = useStore((s) => s.charts);
  const layout = useStore((s) => s.chartLayout);
  const candles = useStore((s) => s.candles);
  const loading = useStore((s) => s.isLoadingData);
  const error = useStore((s) => s.dataError);
  const [line, setLine] = useState(false);
  const [map, setMap] = useState(true);
  const host = useRef<HTMLDivElement>(null);
  const [full, setFull] = useState(false);
  useEffect(() => {
    if (!isPremium && layout !== '1x1') setChartLayout('1x1');
  }, [isPremium, layout, setChartLayout]);
  useEffect(() => {
    const change = () => setFull(document.fullscreenElement === host.current);
    document.addEventListener('fullscreenchange', change);
    return () => document.removeEventListener('fullscreenchange', change);
  }, []);
  const changeInterval = (index: number, interval: Interval) => {
    setChartInterval(charts[index].id, interval);
    if (index === 0) setTimeframe(interval);
  };
  const selector = (index: number) => (
    <select
      aria-label={`Chart ${index + 1} interval`}
      value={charts[index].interval}
      onChange={(e) => changeInterval(index, e.target.value as Interval)}
    >
      {intervals.map((t) => (
        <option key={t}>{t}</option>
      ))}
    </select>
  );
  return (
    <div className="ledger-charts" ref={host}>
      <div className="ledger-toolbar">
        {intervals.map((t) => (
          <button
            key={t}
            aria-pressed={charts[0].interval === t}
            onClick={() => changeInterval(0, t)}
          >
            {t}
          </button>
        ))}
        {selector(0)}
        <button aria-label="Candlesticks" aria-pressed={!line} onClick={() => setLine(false)}>
          <ChartCandlestick />
        </button>
        <button aria-label="Line chart" aria-pressed={line} onClick={() => setLine(true)}>
          <ChartNoAxesCombined />
        </button>
        <button
          className="map-control"
          aria-label="ICT Map"
          aria-pressed={map}
          onClick={() => setMap(!map)}
        >
          <Layers />
          <span>ICT Map</span>
        </button>
        <label title="Chart layout">
          <PanelsLeftBottom />
          <select
            aria-label="Chart layout"
            value={layout}
            onChange={(e) => {
              setChartLayout(e.target.value as ChartLayout);
              setTimeframe('15m');
            }}
          >
            <option value="1x1">Single</option>
            <option disabled={!isPremium} value="2x1">
              Split{!isPremium ? ' · Premium' : ''}
            </option>
            <option disabled={!isPremium} value="2x2">
              Matrix{!isPremium ? ' · Premium' : ''}
            </option>
          </select>
        </label>
        <button
          className="expand-chart"
          aria-label={full ? 'Collapse chart' : 'Expand chart'}
          onClick={() => (full ? document.exitFullscreen() : host.current?.requestFullscreen())}
        >
          {full ? <Minimize /> : <Maximize />}
        </button>
      </div>
      <div className="ledger-plots" data-layout={layout}>
        {charts.map(({ id, interval }, i) => (
          <div key={id}>
            {i > 0 && selector(i)}
            <div className="plot-area">
              {candles[interval]?.length ? (
                <LightweightChart
                  key={`${symbol}-${interval}`}
                  symbol={symbol}
                  interval={interval}
                  candles={candles[interval]}
                  annotations={map && !i ? annotations : empty}
                  line={line}
                />
              ) : (
                <div role="status">
                  {loading ? (
                    'Loading candles…'
                  ) : (
                    <>
                      {error || 'No candles available.'}{' '}
                      <button className="underline" onClick={retry}>
                        Retry
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
