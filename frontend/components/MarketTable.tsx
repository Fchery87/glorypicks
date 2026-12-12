'use client';

import { useCallback, useEffect, useState } from 'react';
import { Plus, X } from 'lucide-react';
import { useStore } from '@/lib/store';
import { pollMarket } from '@/lib/realtime';
import { changeList, useActiveList } from '@/lib/watchlist';
import { dataSourceLabel, summarizeDataSources } from '@/lib/dataSource';
import { getBars, getSignal, type Style } from '@/hooks/useTerminal';
import {
  useMultiSymbolWebSocket,
  type SymbolRealtimeUpdate,
} from '@/hooks/useMultiSymbolWebSocket';
import type { Candle, DataSource, Signal } from '@/types';
import { Change, MarketMark, quote } from './MarketOverview';
import { POPULAR_SYMBOLS } from './TickerSearch';
import { SymbolPicker } from './SymbolPicker';
import { Button } from './ui/button';
import { Input } from './ui/input';

function ListSelect() {
  const lists = useStore((s) => s.watchlists);
  const list = useActiveList();
  return lists.length ? (
    <select
      aria-label="Active watchlist"
      value={list?.id}
      onChange={(e) => useStore.getState().setSelectedWatchlist(e.target.value)}
    >
      {lists.map((l) => (
        <option key={l.id} value={l.id}>
          {l.name}
        </option>
      ))}
    </select>
  ) : null;
}

export function WatchlistEditor() {
  const list = useActiveList();
  const [symbol, edit] = useState('');
  const [busy, setBusy] = useState(false);
  async function save(changes: Parameters<typeof changeList>[1], create = false) {
    if (busy) return;
    setBusy(true);
    try {
      if (await changeList(create ? undefined : list, changes)) edit('');
    } finally {
      setBusy(false);
    }
  }
  function add(value: string) {
    const ticker = value.trim().toUpperCase();
    if (!ticker || list?.symbols.includes(ticker)) return;
    void save({ symbols: [...(list?.symbols ?? []), ticker] });
  }
  return (
    <fieldset disabled={busy} className="space-y-4">
      <div className="flex gap-2 items-center flex-wrap">
        <ListSelect />
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            const name = prompt('New watchlist name')?.trim();
            if (name) void save({ name }, true);
          }}
        >
          New watchlist
        </Button>
        {list && (
          <>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                const name = prompt('Rename watchlist', list.name)?.trim();
                if (name) void save({ name });
              }}
            >
              Rename
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                if (confirm(`Delete ${list.name}?`)) void save(null);
              }}
            >
              Delete
            </Button>
          </>
        )}
      </div>
      <div className="flex gap-2">
        <SymbolPicker
          value={symbol}
          onChange={edit}
          onSelect={add}
          watchlistSymbols={list?.symbols}
          className="min-w-0 flex-1"
        />
        <Button
          onClick={() => add(symbol)}
          disabled={!symbol.trim() || list?.symbols.includes(symbol.toUpperCase())}
        >
          Add
        </Button>
      </div>
      {list?.symbols.map((s) => (
        <div key={s} className="flex gap-3 items-center border-t pt-2">
          <MarketMark symbol={s} />
          {s}
          <button
            className="ml-auto p-2"
            aria-label={`Remove ${s}`}
            onClick={() => save({ symbols: list.symbols.filter((v) => v !== s) })}
          >
            <X size={16} />
          </button>
        </div>
      ))}
    </fieldset>
  );
}

function Spark({ bars }: { bars: Candle[] }) {
  if (bars.length < 2) return <span>—</span>;
  const values = bars.map((bar) => bar.c);
  const low = Math.min(...values),
    range = Math.max(...values) - low;
  const points = values
    .map(
      (p, i) => `${(i * 90) / (values.length - 1)},${range ? 25 - ((p - low) * 22) / range : 14}`
    )
    .join(' ');
  return (
    <svg
      viewBox="0 0 90 28"
      width="90"
      height="28"
      aria-label="Recent trend"
      data-bias={values[values.length - 1] >= values[0] ? 'Bullish' : 'Bearish'}
    >
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

interface Snapshot {
  price?: number;
  priceSource?: DataSource;
  bars?: Candle[];
  source?: DataSource;
  signal?: Signal;
}
function Rows({
  symbols,
  style,
  onSelect,
}: {
  symbols: string[];
  style: Style;
  onSelect?: () => void;
}) {
  const [data, setData] = useState<Record<string, Snapshot>>({});
  const selected = useStore((s) => s.symbol);
  const interval = useStore((s) => s.charts[0].interval);
  const selectedPrice = useStore((s) => s.currentPrice);
  const selectedSource = useStore((s) => s.priceSource);
  const key = symbols.join(',');
  const onUpdate = useCallback(
    ({ symbol, price, signal, message }: SymbolRealtimeUpdate) => {
      if (price == null && (!signal || style !== 'swing')) return;
      setData((old) => ({
        ...old,
        [symbol]: {
          ...old[symbol],
          ...(price != null ? { price, priceSource: message.source } : { signal }),
        },
      }));
    },
    [style]
  );
  useMultiSymbolWebSocket(symbols, { onUpdate });
  useEffect(() => {
    if (!key) return;
    return pollMarket(async (signal) => {
      await Promise.all(
        key.split(',').map(async (symbol) => {
          const [day, analysis] = await Promise.all([
            getBars(symbol, interval, signal).catch(() => null),
            getSignal(symbol, style, signal).catch(() => null),
          ]);
          if (signal.aborted) return;
          setData((old) => ({
            ...old,
            [symbol]: {
              ...old[symbol],
              bars: day?.candles.slice(-40),
              source: day?.source,
              signal:
                analysis &&
                old[symbol]?.signal &&
                Date.parse(old[symbol].signal!.updated_at) > Date.parse(analysis.updated_at)
                  ? old[symbol].signal
                  : (analysis ?? undefined),
            },
          }));
        })
      );
    });
  }, [key, style, interval]);
  return (
    <>
      {symbols.map((symbol) => {
        const { bars = [], price, priceSource, signal, source } = data[symbol] ?? {};
        const primary = symbol === selected && selectedPrice != null;
        const tickSource = primary ? selectedSource : priceSource;
        const last =
          source === 'demo' && bars.length
            ? bars[bars.length - 1].c
            : ((primary ? selectedPrice : price) ?? bars[bars.length - 1]?.c);
        const provider = summarizeDataSources([
          ...(tickSource ? [tickSource] : []),
          ...(source ? [source] : []),
          ...Object.values(signal?.data_sources ?? {}),
        ]);
        const bias = signal
          ? { Buy: 'Bullish', Sell: 'Bearish', Neutral: 'Neutral' }[signal.recommendation]
          : undefined;
        return (
          <button
            className="market-row"
            key={symbol}
            aria-pressed={symbol === selected}
            onClick={() => {
              useStore.getState().setSymbol(symbol);
              onSelect?.();
              window.scrollTo(0, 0);
            }}
          >
            <b>
              <MarketMark symbol={symbol} />
              <span>
                {symbol}
                <small>{provider ? dataSourceLabel(provider) : '—'}</small>
              </span>
            </b>
            <span>{quote(last)}</span>
            <Change
              price={last}
              previous={
                tickSource === 'demo' && source !== 'demo' ? undefined : bars[bars.length - 2]?.c
              }
            />
            <span>
              <Spark bars={bars} />
            </span>
            <span data-bias={bias}>{bias ?? '—'}</span>
          </button>
        );
      })}
    </>
  );
}

export function MarketTable({
  style,
  manage,
  onSelect,
}: {
  style: Style;
  manage?: () => void;
  onSelect?: () => void;
}) {
  const list = useActiveList();
  const interval = useStore((s) => s.charts[0].interval);
  const [query, filter] = useState('');
  const [page, setPage] = useState(0);
  const markets = onSelect
    ? Object.values(POPULAR_SYMBOLS)
        .flat()
        .filter((m) => `${m.symbol} ${m.name}`.toLowerCase().includes(query.toLowerCase()))
        .map((m) => m.symbol)
    : (list?.symbols ?? []);
  const offset = Math.min(page, Math.max(0, Math.ceil(markets.length / 6) - 1)) * 6;
  return (
    <section className={manage ? 'ledger-watch' : 'ledger-screen'}>
      {manage ? (
        <div className="ledger-heading">
          <h2 className="ledger-section-title">Watchlist</h2>
          <ListSelect />
          <button aria-label="Manage watchlists" onClick={manage}>
            <Plus size={18} />
          </button>
        </div>
      ) : (
        <Input
          aria-label="Filter popular markets"
          placeholder="Filter popular markets…"
          value={query}
          onChange={(e) => {
            filter(e.target.value);
            setPage(0);
          }}
        />
      )}
      <div className="market-row ledger-label">
        <span>Market</span>
        <span>Last price</span>
        <span>{interval} change</span>
        <span>Trend</span>
        <span>Signal</span>
      </div>
      <Rows
        key={style + interval}
        symbols={markets.slice(offset, offset + 6)}
        style={style}
        onSelect={onSelect}
      />
      {!markets.length &&
        (manage ? (
          <button className="empty-watch" onClick={manage}>
            <Plus size={16} />
            Add markets to your watchlist
          </button>
        ) : (
          <p className="p-4 text-sm">No markets match this filter.</p>
        ))}
      {markets.length > 6 && (
        <div className="flex items-center justify-between py-2 text-sm">
          <Button variant="ghost" disabled={!offset} onClick={() => setPage(offset / 6 - 1)}>
            Previous
          </Button>
          {offset + 1}–{Math.min(markets.length, offset + 6)} of {markets.length}
          <Button
            variant="ghost"
            disabled={offset + 6 >= markets.length}
            onClick={() => setPage(offset / 6 + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </section>
  );
}
