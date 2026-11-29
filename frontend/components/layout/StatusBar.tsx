'use client';

import { useStore } from '@/lib/store';
import { cn } from '@/lib/utils';
import { dataSourceLabel } from '@/lib/dataSource';
import { Wifi, WifiOff, Activity, Clock, Server, Database } from 'lucide-react';

export function StatusBar() {
  const { wsConnected, wsLatency, health, lastUpdate, isLoadingData, dataSource } = useStore();

  const formatLatency = (latency: number | null) => {
    if (latency === null) return '--';
    return `${latency.toFixed(0)}ms`;
  };

  const formatLastUpdate = (timestamp: number | null) => {
    if (!timestamp) return 'Never';
    const diff = Date.now() - timestamp;
    if (diff < 60000) return `${Math.floor(diff / 1000)}s ago`;
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    return `${Math.floor(diff / 3600000)}h ago`;
  };

  const getProviderStatus = () => {
    if (!health?.providers) return [];
    return Object.entries(health.providers).map(([name, status]: [string, any]) => ({
      name,
      available: status.available,
      latency: status.latency_ms,
    }));
  };

  const providerStatus = getProviderStatus();
  const hasErrors = !wsConnected || providerStatus.some((p) => !p.available);

  return (
    <div
      className={cn(
        'fixed bottom-0 left-0 right-0 z-50 flex h-11 items-center border-t px-4 text-xs backdrop-blur-xl transition-colors duration-300',
        hasErrors ? 'border-error/30 bg-error/[0.07]' : 'border-border-subtle bg-bg-primary/85'
      )}
    >
      {/* Gradient accent line at top of status bar */}
      <div
        aria-hidden
        className="absolute top-0 left-0 right-0 h-px"
        style={{
          background: hasErrors
            ? 'linear-gradient(90deg, transparent 0%, var(--color-error) 30%, var(--color-error) 70%, transparent 100%)'
            : 'linear-gradient(90deg, transparent 0%, var(--color-accent-primary) 25%, var(--color-accent-cyan) 50%, var(--color-accent-primary) 75%, transparent 100%)',
          opacity: hasErrors ? 0.5 : 0.25,
        }}
      />
      <div className="flex flex-1 items-center gap-5 min-w-0">
        <div className="flex items-center gap-2">
          {wsConnected ? (
            <>
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent-bullish opacity-75" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-accent-bullish" />
              </span>
              <Wifi className="h-3.5 w-3.5 text-accent-bullish" />
              <span className="font-mono uppercase tracking-[0.14em] text-text-secondary">
                Connected
              </span>
            </>
          ) : (
            <>
              <WifiOff className="h-3.5 w-3.5 text-error" />
              <span className="font-mono uppercase tracking-[0.14em] text-error">Disconnected</span>
            </>
          )}
        </div>

        {dataSource && (
          <div
            className={cn(
              'flex items-center gap-2 rounded-sm border px-2.5 py-1 font-mono uppercase tracking-[0.12em]',
              dataSource === 'demo'
                ? 'border-warning/40 text-warning'
                : 'border-border-subtle text-text-secondary'
            )}
            title={
              dataSource === 'demo'
                ? 'Synthetic prices. This is not real market data.'
                : `Market data from ${dataSourceLabel(dataSource)}`
            }
          >
            <Database className="h-3.5 w-3.5" />
            {dataSourceLabel(dataSource)}
          </div>
        )}

        {providerStatus.map((provider) => (
          <div
            key={provider.name}
            className="hidden items-center gap-2 rounded-full border border-border-subtle bg-bg-secondary/60 px-2.5 py-1 sm:flex"
          >
            <Server className="h-3.5 w-3.5 text-text-tertiary" />
            <div
              className={cn(
                'w-1.5 h-1.5 rounded-full',
                provider.available ? 'bg-accent-bullish' : 'bg-error'
              )}
            />
            <span className="text-text-secondary capitalize">{provider.name}</span>
            {provider.latency && (
              <span className="text-text-tertiary font-mono">{provider.latency.toFixed(0)}ms</span>
            )}
          </div>
        ))}

        {isLoadingData && (
          <div className="flex items-center gap-2">
            <div className="h-3 w-3 animate-spin rounded-full border-2 border-border-strong border-t-transparent" />
            <span className="text-text-tertiary font-mono uppercase tracking-[0.12em]">
              Syncing
            </span>
          </div>
        )}
      </div>

      <div className="flex items-center gap-4 shrink-0">
        {wsConnected && (
          <div className="hidden sm:flex items-center gap-2">
            <Activity className="h-3.5 w-3.5 text-text-tertiary" />
            <span className="text-text-secondary font-mono tabular-nums">
              {formatLatency(wsLatency)}
            </span>
          </div>
        )}

        <div className="flex items-center gap-2">
          <Clock className="h-3.5 w-3.5 text-text-tertiary" />
          <span className="text-text-secondary tabular-nums">{formatLastUpdate(lastUpdate)}</span>
        </div>

        <div className="hidden font-mono uppercase tracking-[0.18em] text-accent-primary/85 md:block">
          GloryPicks · v3
        </div>
      </div>
    </div>
  );
}
