'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { useStore } from '@/lib/store';
import { Input } from '@/components/ui/input';
import { cn } from '@/lib/utils';
import { Search, X, Command, TrendingUp, Star, Sparkles } from 'lucide-react';
import { recordRecentSymbol, searchSymbols, type SymbolResult } from '@/lib/symbolApi';
import { ASSET_CLASS_LABELS, ASSET_CLASS_OPTIONS, type AssetClass } from '@/types';

type PopularSymbol = { symbol: string; name: string; sector: string };
type SymbolFilter = AssetClass | 'all';

const POPULAR_SYMBOLS: Record<AssetClass, readonly PopularSymbol[]> = {
  stock: [
    { symbol: 'AAPL', name: 'Apple Inc.', sector: 'Technology' },
    { symbol: 'MSFT', name: 'Microsoft Corp.', sector: 'Technology' },
    { symbol: 'GOOGL', name: 'Alphabet Inc.', sector: 'Technology' },
    { symbol: 'AMZN', name: 'Amazon.com Inc.', sector: 'Consumer' },
    { symbol: 'TSLA', name: 'Tesla Inc.', sector: 'Automotive' },
    { symbol: 'NVDA', name: 'NVIDIA Corp.', sector: 'Technology' },
    { symbol: 'META', name: 'Meta Platforms', sector: 'Technology' },
    { symbol: 'NFLX', name: 'Netflix Inc.', sector: 'Entertainment' },
  ],
  crypto: [
    { symbol: 'BTC-USD', name: 'Bitcoin', sector: 'Cryptocurrency' },
    { symbol: 'ETH-USD', name: 'Ethereum', sector: 'Cryptocurrency' },
    { symbol: 'SOL-USD', name: 'Solana', sector: 'Cryptocurrency' },
    { symbol: 'ADA-USD', name: 'Cardano', sector: 'Cryptocurrency' },
    { symbol: 'DOT-USD', name: 'Polkadot', sector: 'Cryptocurrency' },
    { symbol: 'XRP-USD', name: 'XRP', sector: 'Cryptocurrency' },
  ],
  forex: [
    { symbol: 'EURUSD', name: 'EUR/USD', sector: 'Forex' },
    { symbol: 'GBPUSD', name: 'GBP/USD', sector: 'Forex' },
    { symbol: 'USDJPY', name: 'USD/JPY', sector: 'Forex' },
    { symbol: 'AUDUSD', name: 'AUD/USD', sector: 'Forex' },
    { symbol: 'USDCAD', name: 'USD/CAD', sector: 'Forex' },
  ],
  index: [
    { symbol: 'SPY', name: 'S&P 500 ETF', sector: 'Index' },
    { symbol: 'QQQ', name: 'NASDAQ 100 ETF', sector: 'Index' },
    { symbol: 'DIA', name: 'Dow Jones ETF', sector: 'Index' },
    { symbol: 'IWM', name: 'Russell 2000 ETF', sector: 'Index' },
    { symbol: 'VTI', name: 'Total Market ETF', sector: 'Index' },
  ],
  commodity: [{ symbol: 'XAUUSD', name: 'Gold / US Dollar', sector: 'Metals' }],
  bond: [{ symbol: 'US10Y', name: 'US 10Y Treasury', sector: 'Government bonds' }],
  fixed_income: [{ symbol: 'US02Y', name: 'US 2Y Treasury', sector: 'Government bonds' }],
  etf: [{ symbol: 'VOO', name: 'Vanguard S&P 500 ETF', sector: 'Index' }],
  derivative: [{ symbol: 'VOL100', name: 'Volatility 100 Index', sector: 'Synthetic index' }],
};

const FILTER_OPTIONS: readonly { value: SymbolFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  ...ASSET_CLASS_OPTIONS,
];

export { POPULAR_SYMBOLS };

export function TickerSearch() {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [activeClass, setActiveClass] = useState<SymbolFilter>('all');
  const [backendResults, setBackendResults] = useState<SymbolResult[] | null>(null);
  const [recent, setRecent] = useState<SymbolResult[]>([]);
  const [trending, setTrending] = useState<SymbolResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const symbol = useStore((s) => s.symbol);
  const setSymbol = useStore((s) => s.setSymbol);
  const watchlists = useStore((s) => s.watchlists);
  const inputRef = useRef<HTMLInputElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (
        (e.metaKey || e.ctrlKey) &&
        e.key === 'k' &&
        !document.querySelector('[aria-modal="true"]')
      ) {
        e.preventDefault();
        setIsOpen(true);
        setTimeout(() => inputRef.current?.focus(), 0);
      }
      if (e.key === 'Escape' && isOpen) {
        setIsOpen(false);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isOpen]);

  const handleSelect = (newSymbol: string) => {
    setSymbol(newSymbol);
    void recordRecentSymbol(newSymbol).catch(() => undefined);
    setIsOpen(false);
    setQuery('');
  };

  const getFallbackSymbols = useCallback((): SymbolResult[] => {
    const allSymbols = Object.entries(POPULAR_SYMBOLS).flatMap(([category, symbols]) =>
      symbols.map((s) => ({ ...s, asset_class: category as AssetClass }))
    );

    let filtered = allSymbols;

    if (activeClass !== 'all') {
      filtered = allSymbols.filter((s) => s.asset_class === activeClass);
    }

    if (query) {
      const lowerQuery = query.toLowerCase();
      filtered = filtered.filter(
        (s) =>
          s.symbol.toLowerCase().includes(lowerQuery) || s.name.toLowerCase().includes(lowerQuery)
      );
    }

    return filtered.map((item) => ({
      symbol: item.symbol,
      name: item.name,
      asset_class: item.asset_class,
      sector: item.sector,
      has_live_data: false,
    }));
  }, [activeClass, query]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setIsSearching(true);
      try {
        const response = await searchSymbols(query, activeClass, controller.signal);
        setBackendResults(response.results);
        setRecent(response.recent);
        setTrending(response.trending);
      } catch {
        if (!controller.signal.aborted) {
          setBackendResults(null);
          setRecent([]);
          setTrending([]);
        }
      } finally {
        if (!controller.signal.aborted) setIsSearching(false);
      }
    }, 250);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [query, activeClass]);

  const filteredSymbols = backendResults ?? getFallbackSymbols();
  const sections = query
    ? [{ title: 'Results', items: filteredSymbols }]
    : [
        { title: 'Recent', items: recent.length ? recent : filteredSymbols.slice(0, 5) },
        { title: 'Trending', items: trending.length ? trending : filteredSymbols.slice(5, 10) },
      ];
  const isInWatchlist = (sym: string) => watchlists.some((w) => w.symbols.includes(sym));

  return (
    <div ref={containerRef} className="relative w-full max-w-md">
      <button
        id="ledger-search"
        aria-label="Search markets"
        aria-expanded={isOpen}
        onClick={() => {
          setIsOpen(true);
          setTimeout(() => inputRef.current?.focus(), 0);
        }}
        className={cn(
          'group relative w-full flex items-center gap-3 rounded-lg border px-3.5 py-2 text-left transition-all duration-200',
          isOpen
            ? 'bg-bg-tertiary border-accent-primary/55 shadow-[0_0_0_3px_color-mix(in_oklch,var(--color-accent-primary)_15%,transparent)]'
            : 'bg-bg-secondary/70 border-border-default hover:border-accent-primary/40 hover:bg-bg-tertiary/70'
        )}
      >
        <Search
          className={cn(
            'h-4 w-4 transition-colors',
            isOpen ? 'text-accent-primary' : 'text-text-tertiary'
          )}
        />
        <span className="flex-1 text-text-secondary text-sm">Search markets…</span>
        <span className="hidden sm:inline-flex items-center gap-1 text-text-tertiary">
          <kbd className="inline-flex items-center gap-1 px-1.5 py-0.5 bg-bg-tertiary border border-border-default rounded-sm text-[10px] font-mono">
            <Command className="h-3 w-3" />
            <span>K</span>
          </kbd>
        </span>
      </button>

      {isOpen && (
        <div
          className={cn(
            'ledger-search-menu z-40 overflow-hidden border border-border-default bg-bg-panel shadow-xl',
            'origin-top'
          )}
          style={{
            animation: 'dropdownIn 180ms cubic-bezier(0.23, 1, 0.32, 1) both',
          }}
        >
          <div className="p-3 border-b border-border-subtle">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-text-tertiary" />
              <Input
                ref={inputRef}
                type="text"
                placeholder="Search tickers…"
                aria-label="Find a market"
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !isSearching && sections[0]?.items[0])
                    handleSelect(sections[0].items[0].symbol);
                }}
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setBackendResults(null);
                }}
                className="pl-9 pr-9 h-9 font-mono text-sm"
              />
              {query && (
                <button
                  onClick={() => setQuery('')}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-text-tertiary hover:text-text-primary transition-colors"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1 p-2 border-b border-border-subtle overflow-x-auto scrollbar-hide">
            {FILTER_OPTIONS.map((category) => (
              <button
                key={category.value}
                onClick={() => setActiveClass(category.value)}
                className={cn(
                  'px-2.5 py-1.5 text-[11px] font-medium font-mono uppercase tracking-[0.12em] rounded-md whitespace-nowrap transition-all',
                  activeClass === category.value
                    ? 'bg-accent-primary/15 text-accent-primary border border-accent-primary/30'
                    : 'text-text-tertiary hover:text-text-secondary hover:bg-bg-tertiary border border-transparent'
                )}
              >
                {category.label}
              </button>
            ))}
          </div>

          <div className="max-h-80 overflow-y-auto">
            {isSearching ? (
              <div className="p-8 text-center text-text-secondary text-sm">
                Searching symbols...
              </div>
            ) : filteredSymbols.length === 0 ? (
              <div className="p-8 text-center">
                <Search className="h-8 w-8 text-text-tertiary mx-auto mb-3" />
                <p className="text-text-secondary text-sm">No symbols found</p>
                <p className="text-text-tertiary text-xs mt-1">Try a different search term</p>
              </div>
            ) : (
              <div className="p-1.5">
                {sections.map((section) => (
                  <div key={section.title}>
                    {!query && (
                      <p className="px-3 pt-2 pb-1 text-[10px] font-mono uppercase tracking-[0.14em] text-text-tertiary">
                        {section.title}
                      </p>
                    )}
                    {section.items.map((item) => {
                      const isActive = symbol === item.symbol;
                      return (
                        <button
                          key={item.symbol}
                          className={cn(
                            'group flex w-full text-left cursor-pointer items-center justify-between px-3 py-2.5 transition-colors duration-150',
                            isActive
                              ? 'bg-accent-primary/8 border border-accent-primary/20'
                              : 'border border-transparent hover:bg-bg-tertiary'
                          )}
                          onClick={() => handleSelect(item.symbol)}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <div
                              className={cn(
                                'flex h-7 w-7 items-center justify-center rounded-md border',
                                isActive
                                  ? 'border-accent-primary/40 bg-accent-primary/10 text-accent-primary'
                                  : 'border-border-subtle bg-bg-tertiary text-text-tertiary'
                              )}
                            >
                              <TrendingUp className="h-3.5 w-3.5" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span
                                  className={cn(
                                    'font-mono text-sm font-semibold tracking-[0.04em]',
                                    isActive ? 'text-accent-primary' : 'text-text-primary'
                                  )}
                                >
                                  {item.symbol}
                                </span>
                                {isActive && (
                                  <span className="inline-flex items-center gap-1 text-[9px] px-1.5 py-0.5 bg-accent-primary/15 text-accent-primary rounded font-mono uppercase tracking-[0.14em]">
                                    <Sparkles className="h-2.5 w-2.5" />
                                    Active
                                  </span>
                                )}
                                {isInWatchlist(item.symbol) && (
                                  <Star className="h-3 w-3 text-accent-primary fill-accent-primary" />
                                )}
                                {item.has_live_data === false && (
                                  <span
                                    className="inline-flex items-center rounded-sm border border-warning/30 bg-warning/10 px-1.5 py-0.5 text-[9px] font-mono uppercase tracking-[0.08em] text-warning"
                                    title="Listing only — no live data"
                                  >
                                    Listing only — no live data
                                  </span>
                                )}
                              </div>
                              <p className="text-text-tertiary text-xs truncate">
                                {item.name}
                                {[item.exchange, item.currency, item.sector].filter(Boolean)
                                  .length > 0 && (
                                  <span className="ml-2 text-[10px]">
                                    {[item.exchange, item.currency, item.sector]
                                      .filter(Boolean)
                                      .join(' · ')}
                                  </span>
                                )}
                              </p>
                            </div>
                          </div>
                          <span className="text-text-tertiary text-[10px] uppercase tracking-[0.14em] font-mono">
                            {ASSET_CLASS_LABELS[item.asset_class]}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="px-3 py-2 border-t border-border-subtle bg-bg-tertiary/40 flex items-center justify-between text-[10px] text-text-tertiary font-mono uppercase tracking-[0.14em]">
            <span>
              {filteredSymbols.length} result{filteredSymbols.length === 1 ? '' : 's'}
            </span>
            <span className="flex items-center gap-1">
              Press{' '}
              <kbd className="px-1.5 py-0.5 bg-bg-tertiary border border-border-default rounded-sm">
                Esc
              </kbd>{' '}
              to close
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
