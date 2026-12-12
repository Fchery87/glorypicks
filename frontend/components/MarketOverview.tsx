'use client';

import { useState, useEffect } from 'react';
import {
  ArrowDownRight,
  ArrowUpRight,
  BellPlus,
  ChevronDown,
  ChevronRight,
  Star,
  Bitcoin,
} from 'lucide-react';
import { useStore } from '@/lib/store';
import { formatPrice, formatVolume } from '@/lib/utils';
import { dataSourceLabel, summarizeDataSources } from '@/lib/dataSource';
import { useActiveList, changeList } from '@/lib/watchlist';

export function MarketMark({ symbol }: { symbol: string }) {
  const ticker = symbol.split(/[-/]/)[0];
  return (
    <span aria-hidden className="market-mark" data-ticker={ticker}>
      {ticker === 'BTC' ? (
        <Bitcoin size={20} />
      ) : ticker === 'AAPL' ? (
        <svg viewBox="0 0 32 32" fill="currentColor">
          <path d="M19 8q-1 1-3 1 0-4 5-5 0 2-2 4m4 10q0 2 3 3-3 7-6 6-4-2-7 0-4 1-7-8-2-12 8-9 2 1 4 0 5-2 8 2-4 2-3 6" />
        </svg>
      ) : ticker === 'ETH' ? (
        '♦'
      ) : (
        ticker.slice(0, 1)
      )}
    </span>
  );
}
export function Change({ price, previous }: { price?: number; previous?: number }) {
  if (price == null || !previous) return <span>—</span>;
  const pct = (price / previous - 1) * 100;
  const Icon = pct < 0 ? ArrowDownRight : ArrowUpRight;
  return (
    <span
      className="ledger-change"
      title="Change since previous candle close"
      data-bias={pct < 0 ? 'Bearish' : pct > 0 ? 'Bullish' : 'Neutral'}
    >
      {pct !== 0 && <Icon size={16} />}
      {pct > 0 ? '+' : ''}
      {pct.toFixed(2)}%
    </span>
  );
}
export function quote(value?: number) {
  return value == null ? '—' : formatPrice(value, value < 10 ? 5 : 2);
}

export function Quote({ onAlert }: { onAlert: () => void }) {
  const symbol = useStore((s) => s.symbol);
  const interval = useStore((s) => s.charts[0].interval);
  const series = useStore((s) => s.candles[s.charts[0].interval]);
  const bar = series[series.length - 1];
  const streamed = useStore((s) => s.currentPrice);
  // Demo ticks and candles are generated independently. Quote the plotted series.
  const priceSource = useStore((s) => s.priceSource);
  const demo = useStore((s) => s.dataSource === 'demo');
  const price = demo && bar ? bar.c : (streamed ?? bar?.c);
  const source = useStore((s) =>
    summarizeDataSources([
      ...(s.priceSource ? [s.priceSource] : []),
      ...(s.dataSource ? [s.dataSource] : []),
      ...Object.values(s.signal?.data_sources ?? {}),
      ...(s.ictMap?.source ? [s.ictMap.source] : []),
    ])
  );
  const connected = useStore((s) => s.wsConnected);
  const latency = useStore((s) => s.wsLatency);
  const list = useActiveList();
  const [saving, setSaving] = useState(false);
  const saved = list?.symbols.includes(symbol) ?? false;
  async function star() {
    setSaving(true);
    const symbols =
      saved && list ? list.symbols.filter((s) => s !== symbol) : [...(list?.symbols ?? []), symbol];
    try {
      await changeList(list, { symbols });
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="ledger-quote">
      <div>
        <h1>
          <button onClick={() => document.getElementById('ledger-search')?.click()}>
            <MarketMark symbol={symbol} />
            {symbol}
            <ChevronDown size={16} />
          </button>
          <button
            className="favorite"
            aria-label={`Watch ${symbol}`}
            title={list?.name ?? 'Watchlist'}
            disabled={saving}
            aria-pressed={saved}
            onClick={star}
          >
            <Star size={16} fill={saved ? 'currentColor' : 'none'} />
          </button>
          <span
            className="ledger-source"
            title={
              connected
                ? `Connected${latency === null ? '' : ` · ${latency}ms`}`
                : 'Stream disconnected'
            }
          >
            {source ? dataSourceLabel(source) : 'Awaiting data'}
            {!connected && source ? ' · Offline' : ''}
          </span>
        </h1>
        <div className="ledger-price-line">
          <b>
            {price != null && !/^[A-Z]{6}$/.test(symbol) ? '$' : ''}
            {quote(price)}
          </b>
          <Change
            price={price}
            previous={priceSource === 'demo' && !demo ? undefined : series[series.length - 2]?.c}
          />
        </div>
      </div>
      <dl>
        {[
          ['High', quote(bar?.h)],
          ['Low', quote(bar?.l)],
          ['Volume', bar ? formatVolume(bar.v) : '—'],
        ].map(([label, v]) => (
          <div key={label}>
            <dt className="ledger-label">
              {interval} {label}
            </dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      <button className="ledger-alert" onClick={onAlert} aria-label="Set alert">
        <BellPlus size={17} />
        <span>Set alert</span>
      </button>
    </div>
  );
}

const sessions = [
  ['Tokyo', 0],
  ['London', 7],
  ['New York', 12],
] as const;
export function Sessions({ details }: { details: () => void }) {
  const [now, setNow] = useState<Date>();
  useEffect(() => {
    setNow(new Date());
    const timer = setInterval(() => setNow(new Date()), 15000);
    return () => clearInterval(timer);
  }, []);
  const progress = now ? ((now.getUTCHours() + now.getUTCMinutes() / 60) / 24) * 100 : null;
  return (
    <section className="ledger-sessions">
      <div className="ledger-heading">
        <h2 className="ledger-section-title">Market sessions</h2>
        <span className="ledger-label">{now?.toISOString().slice(11, 16) ?? '—'} UTC</span>
      </div>
      <div className="session-tracks">
        {sessions.map(([city, start]) => (
          <div key={city}>
            <span>{city}</span>
            <div className="session-track" title={`${start}:00 – ${start + 9}:00 UTC · indicative`}>
              <i style={{ left: `${(start / 24) * 100}%` }} />
              {progress !== null && <b style={{ left: `${progress}%` }} />}
            </div>
          </div>
        ))}
        <div>
          <span />
          <div className="ledger-label flex justify-between">
            {['00', '06', '12', '18', '24'].map((h) => (
              <span key={h}>{h}</span>
            ))}
          </div>
        </div>
      </div>
      <button className="ledger-details ledger-label" onClick={details}>
        Kill zone analysis
        <ChevronRight size={16} />
      </button>
    </section>
  );
}
