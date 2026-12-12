'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Bell, BookOpen, ChartCandlestick, Radar, Settings } from 'lucide-react';
import { ThemeToggle } from '@/components/ThemeToggle';
import { TickerSearch } from '@/components/TickerSearch';

export function Header({ onScreen, onAlerts }: { onScreen?: () => void; onAlerts?: () => void }) {
  const path = usePathname();
  return (
    <header className="ledger-header ledger-width">
      <Link href="/" className="ledger-brand">
        <svg viewBox="0 0 42 36" width="37" height="32" fill="currentColor" aria-hidden="true">
          <path d="M0 32 10 14h8L8 32zm12 0L28 4h9L21 32zm13 0 8-14h8l-8 14z" />
        </svg>
        GloryPicks
      </Link>
      <nav aria-label="Main">
        <Link href="/" aria-current={path === '/' ? 'page' : undefined}>
          <ChartCandlestick />
          Terminal
        </Link>
        {onScreen && (
          <button onClick={onScreen}>
            <Radar />
            Screener
          </button>
        )}
        <Link href="/journal" aria-current={path === '/journal' ? 'page' : undefined}>
          <BookOpen />
          Journal
        </Link>
      </nav>
      <div className="ledger-actions">
        {path === '/' && <TickerSearch />}
        {onAlerts && (
          <button aria-label="Manage alerts" title="Alerts" onClick={onAlerts}>
            <Bell size={18} />
          </button>
        )}
        <ThemeToggle />
        <Link
          href="/settings"
          aria-label="Settings"
          title="Settings"
          aria-current={path === '/settings' ? 'page' : undefined}
        >
          <Settings size={18} />
        </Link>
      </div>
    </header>
  );
}
