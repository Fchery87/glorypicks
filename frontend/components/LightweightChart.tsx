'use client';

import { useEffect, useRef } from 'react';
import {
  createChart,
  type ISeriesApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from 'lightweight-charts';
import { useStore } from '@/lib/store';
import type { ICTAnnotation, Interval, Candle } from '@/types';

interface ChartProps {
  symbol: string;
  interval: Interval;
  candles: Candle[];
  annotations: ICTAnnotation[];
  line: boolean;
}

export function LightweightChart({ symbol, interval, candles, annotations, line }: ChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const chartRef = useRef<ReturnType<typeof createChart> | null>(null);
  const seriesRef = useRef<ISeriesApi<'Line'> | ISeriesApi<'Candlestick'> | null>(null);
  const volumeRef = useRef<ISeriesApi<'Histogram'> | null>(null);
  const { chartShowGrid, chartShowVolume } = useStore((s) => s.preferences.display);

  useEffect(() => {
    const node = host.current!;
    const chart = createChart(node, {
      autoSize: true,
      layout: {
        background: { color: 'transparent' },
        fontSize: 11,
        fontFamily: getComputedStyle(node).fontFamily,
      },
      timeScale: { timeVisible: true, secondsVisible: false, rightOffset: 5 },
      handleScroll: { vertTouchDrag: false },
      handleScale: { axisPressedMouseMove: false },
    });
    const series = line ? chart.addLineSeries({ lineWidth: 2 }) : chart.addCandlestickSeries();
    const volume = chart.addHistogramSeries({
      priceScaleId: 'volume',
      priceFormat: { type: 'volume' },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
    chartRef.current = chart;
    seriesRef.current = series;
    volumeRef.current = volume;
    return () => {
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      volumeRef.current = null;
    };
  }, [line]);

  useEffect(() => {
    const chart = chartRef.current!,
      series = seriesRef.current!,
      volume = volumeRef.current!;
    const initial = !series.data().length;
    const precision = candles[candles.length - 1].c < 10 ? 5 : 2;
    series.applyOptions({ priceFormat: { type: 'price', precision, minMove: 10 ** -precision } });
    series.setData(
      candles.map(({ t, o, h, l, c }) => ({
        time: t as UTCTimestamp,
        open: o,
        high: h,
        low: l,
        close: c,
        value: c,
      }))
    );
    const count = Math.min(90, Math.max(30, Math.floor(host.current!.clientWidth / 9)));
    if (initial)
      chart.timeScale().setVisibleLogicalRange({
        from: Math.max(0, candles.length - count),
        to: candles.length + 5,
      });

    // Theme changes update the existing canvas in place, preserving pan and zoom.
    const draw = () => {
      const style = getComputedStyle(host.current!);
      const token = (name: string) => style.getPropertyValue(`--color-${name}`).trim();
      const up = token('accent-bullish'),
        down = token('accent-bearish'),
        accent = token('accent-primary');
      const grid = { color: token('border-subtle'), visible: chartShowGrid };
      const crosshair = { color: accent, labelBackgroundColor: token('primary') };
      chart.applyOptions({
        layout: { textColor: token('text-secondary') },
        grid: { vertLines: grid, horzLines: grid },
        crosshair: { vertLine: crosshair, horzLine: crosshair },
        rightPriceScale: {
          borderVisible: false,
          scaleMargins: { top: 0.07, bottom: chartShowVolume ? 0.22 : 0.07 },
        },
        timeScale: { borderVisible: false },
      });
      series.applyOptions({
        color: accent,
        upColor: up,
        downColor: down,
        borderUpColor: up,
        borderDownColor: down,
        wickUpColor: up,
        wickDownColor: down,
      });
      volume.applyOptions({ visible: chartShowVolume });
      volume.setData(
        candles.map((bar) => ({
          time: bar.t as UTCTimestamp,
          value: bar.v,
          color: (bar.c >= bar.o ? up : down) + '66',
        }))
      );
      const markers: SeriesMarker<Time>[] = [];
      const levels = [];
      for (const a of annotations) {
        if (a.render_type === 'level' && a.price != null) {
          const liquidity = a.concept === 'liquidity_pool';
          levels.push(
            series.createPriceLine({
              price: a.price,
              color:
                a.concept === 'stop_loss'
                  ? down
                  : a.concept === 'take_profit'
                    ? up
                    : liquidity
                      ? accent + '99'
                      : accent,
              lineWidth: 1,
              lineStyle: 2,
              axisLabelVisible: !liquidity,
              title: liquidity ? '' : a.label,
            })
          );
        } else if (a.render_type === 'marker' && a.start_time) {
          const bear = a.direction === 'bearish';
          markers.push({
            time: a.start_time as UTCTimestamp,
            position: bear ? 'aboveBar' : 'belowBar',
            color: bear ? down : up,
            shape: a.concept === 'liquidity_sweep' ? 'arrowDown' : 'circle',
            text: a.label,
          });
        }
      }
      series.setMarkers(markers.sort((a, b) => Number(a.time) - Number(b.time)));
      return levels;
    };
    let lines = draw();
    const clear = () => lines.forEach((level) => series.removePriceLine(level));
    const observer = new MutationObserver(() => {
      clear();
      lines = draw();
    });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => {
      observer.disconnect();
      if (chartRef.current === chart) clear();
    };
  }, [line, candles, chartShowGrid, chartShowVolume, annotations]);

  return (
    <div
      ref={host}
      className="absolute inset-0 font-mono"
      role="img"
      aria-label={`${symbol} ${interval} ${line ? 'line' : 'candlestick'} chart, last close ${candles[candles.length - 1]?.c}`}
    />
  );
}
