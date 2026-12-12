'use client';

import { useMemo, useState } from 'react';
import { Header } from '@/components/layout/Header';
import { Quote, Sessions } from '@/components/MarketOverview';
import { MarketTable, WatchlistEditor } from '@/components/MarketTable';
import { SignalCard } from '@/components/SignalCard';
import { MultiChartGrid } from '@/components/MultiChartGrid';
import { PositionCalculator } from '@/components/PositionCalculator';
import { KillZoneIndicator } from '@/components/KillZoneIndicator';
import { ICTMapPanel } from '@/components/ICTMapPanel';
import { TradePlanPanel } from '@/components/TradePlanPanel';
import { CreateAlertDialog } from '@/components/CreateAlertDialog';
import { AlertManager } from '@/components/AlertManager';
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog';
import { useTerminal } from '@/hooks/useTerminal';
import { filterICTAnnotations } from '@/lib/ict-map';
import { useStore } from '@/lib/store';

type Panel =
  | 'Screener'
  | 'Watchlists'
  | 'Alerts'
  | 'Signal details'
  | 'Trade plan'
  | 'Market sessions'
  | 'Set alert';

export default function HomePage() {
  const [panel, open] = useState<Panel | null>(null);
  const [mode, setMode] = useState<'beginner' | 'pro'>('beginner');
  const { symbol, style, chooseStyle, interval, isPremium, retry } = useTerminal();
  const ictMap = useStore((s) => s.ictMap);
  const signal = useStore((s) => s.signal);
  const compact = useStore((s) => s.preferences.display.compactMode);
  const loading = useStore((s) => s.isLoadingICTMap);
  const mapError = useStore((s) => s.ictMapError);
  const { disclaimerAcknowledged, minRiskReward } = useStore((s) => s.tradePlanPreferences);
  const { setMinRiskReward, acknowledgeTradePlanDisclaimer } = useStore.getState();
  const map = !loading && ictMap?.symbol === symbol && ictMap.interval === interval ? ictMap : null;
  const plan = map?.trade_plan;
  const annotations = useMemo(
    () =>
      filterICTAnnotations(map?.annotations ?? [], {
        mode,
        showAnnotations: !!map,
        tradePlan: disclaimerAcknowledged ? map?.trade_plan : null,
      }),
    [map, mode, disclaimerAcknowledged]
  );
  const entry = plan?.entry_zone_low;
  const stop = plan?.stop_loss;
  const target = plan?.take_profits[0]?.price;
  const close = () => open(null);
  return (
    <>
      <Header onScreen={() => open('Screener')} onAlerts={() => open('Alerts')} />
      <main className="ledger-width ledger-terminal" data-compact={compact}>
        <section className="ledger-price">
          <Quote onAlert={() => open('Set alert')} />
          <MultiChartGrid annotations={annotations} isPremium={isPremium} retry={retry} />
        </section>
        <SignalCard
          style={style}
          chooseStyle={chooseStyle}
          retry={retry}
          details={() => open('Signal details')}
          viewPlan={() => open('Trade plan')}
        />
        <MarketTable style={style} manage={() => open('Watchlists')} />
        <Sessions details={() => open('Market sessions')} />
      </main>
      <CreateAlertDialog
        open={panel === 'Set alert'}
        onOpenChange={(v) => {
          if (!v) close();
        }}
        defaultSymbol={symbol}
      />
      {panel && panel !== 'Set alert' && (
        <Dialog open onOpenChange={close}>
          <DialogContent aria-label={panel} className="max-w-2xl space-y-4">
            {panel !== 'Alerts' && <DialogTitle>{panel}</DialogTitle>}
            {panel === 'Alerts' && <AlertManager />}
            {panel === 'Watchlists' && <WatchlistEditor />}
            {panel === 'Screener' && <MarketTable style={style} onSelect={close} />}
            {panel === 'Market sessions' && <KillZoneIndicator />}
            {(panel === 'Trade plan' || panel === 'Signal details') && (
              <>
                <p className="ledger-label">
                  {symbol} · {interval} map · {style} signal
                  {map && (
                    <>
                      {' '}
                      · Map updated{' '}
                      <time dateTime={map.updated_at}>
                        {new Date(map.updated_at).toLocaleTimeString()}
                      </time>
                    </>
                  )}
                </p>
                <ICTMapPanel
                  ictMap={map}
                  mode={mode}
                  onModeChange={setMode}
                  minRiskReward={minRiskReward}
                  onMinRiskRewardChange={setMinRiskReward}
                />
                {loading && <p role="status">Refreshing analysis…</p>}
                {mapError && (
                  <p role="alert" className="text-error">
                    {mapError}{' '}
                    <button className="underline" onClick={retry}>
                      Retry
                    </button>
                  </p>
                )}
                {panel === 'Signal details' && (
                  <ul className="divide-y text-sm">
                    {signal?.rationale?.map((reason, i) => (
                      <li className="py-2" key={i}>
                        {reason.replace(/^[\p{Extended_Pictographic}\s•\uFE0F]+/u, '')}
                      </li>
                    ))}
                  </ul>
                )}
                {panel === 'Trade plan' && map && (
                  <>
                    <TradePlanPanel
                      tradePlan={map.trade_plan}
                      disclaimerAcknowledged={disclaimerAcknowledged}
                      onAcknowledge={acknowledgeTradePlanDisclaimer}
                    />
                    {plan?.status === 'unlocked' &&
                    disclaimerAcknowledged &&
                    entry &&
                    stop &&
                    target &&
                    entry !== stop ? (
                      <PositionCalculator
                        signal={{
                          entry_price: entry,
                          stop_loss: stop,
                          take_profit: target,
                          recommendation: plan.direction ?? 'neutral',
                          strength: plan.confidence ?? 0,
                        }}
                      />
                    ) : null}
                  </>
                )}
              </>
            )}
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}
