'use client';

import { ChevronRight, LockKeyhole, Minus, TrendingUp, TrendingDown } from 'lucide-react';
import { useStore } from '@/lib/store';
import type { Style } from '@/hooks/useTerminal';
import type { Signal } from '@/types';

function Gauge({ signal }: { signal: Signal }) {
  const score = Math.max(0, Math.min(100, Math.round(signal.strength)));
  const bias = { Buy: 'Bullish', Sell: 'Bearish', Neutral: 'Neutral' }[signal.recommendation];
  const arc = 'M16 119 A104 104 0 0 1 224 119';
  return (
    <div className="ledger-gauge" data-bias={bias}>
      <svg viewBox="0 0 240 136" role="img" aria-label={`${score} out of 100`}>
        <defs>
          <linearGradient id="meter">
            <stop stopColor="currentColor" stopOpacity=".42" />
            <stop offset="1" stopColor="currentColor" />
          </linearGradient>
        </defs>
        <path
          d={arc}
          stroke="var(--color-border-default)"
          fill="none"
          strokeWidth="15"
          pathLength="100"
          strokeDasharray="1.4 0.6"
        />
        <path
          d={arc}
          stroke="url(#meter)"
          fill="none"
          strokeWidth="15"
          pathLength="100"
          strokeDasharray={'1.4 0.6 '.repeat(Math.round(score / 2)) + '0 100'}
        />
        <path transform={`rotate(${score * 1.8} 120 119)`} d="M34 119l9-4v8z" fill="currentColor" />
        <text
          x="120"
          y="87"
          fontSize="62"
          letterSpacing="-3"
          fill="var(--color-text-primary)"
          textAnchor="middle"
        >
          {score}
        </text>
        <text x="120" y="115" fontSize="12" fill="var(--color-text-secondary)" textAnchor="middle">
          out of 100
        </text>
      </svg>
      <em>{bias}</em>
    </div>
  );
}

interface Props {
  style: Style;
  chooseStyle: (style: Style) => void;
  retry: () => void;
  details: () => void;
  viewPlan: () => void;
}
export function SignalCard({ style, chooseStyle, retry, details, viewPlan }: Props) {
  const signal = useStore((s) => s.signal);
  const error = useStore((s) => s.signalError);
  const loading = useStore((s) => s.isLoadingSignal);
  const status = useStore((s) => s.ictMap?.trade_plan.status);
  const labels =
    style === 'scalp'
      ? { d1: 'Daily context', h1: '1-hour bias', m15: '15-minute confirmation' }
      : { d1: 'Daily bias', h1: '1-hour confirmation', m15: '15-minute structure' };
  return (
    <section className="ledger-signal card-base">
      <div className="flex items-center justify-between gap-2">
        <h2 className="ledger-section-title">Signal strength</h2>
        <div className="ledger-style">
          {(['swing', 'scalp'] as const).map((s) => (
            <button key={s} onClick={() => chooseStyle(s)} aria-pressed={style === s}>
              {s}
            </button>
          ))}
        </div>
      </div>
      {signal && !loading ? (
        <Gauge signal={signal} />
      ) : (
        <div role="status" className="m-auto text-center text-sm">
          {loading ? (
            'Calculating signal…'
          ) : (
            <>
              {error || 'No signal available.'}{' '}
              <button className="underline" onClick={retry}>
                Retry
              </button>
            </>
          )}
        </div>
      )}
      <button className="ledger-details ledger-label" onClick={details}>
        ICT confluence <ChevronRight size={16} />
      </button>
      <ul>
        {Object.entries(labels).map(([key, label]) => {
          const value = !loading ? signal?.breakdown?.[key as keyof typeof labels] : undefined;
          const Icon =
            value === 'Bullish' ? TrendingUp : value === 'Bearish' ? TrendingDown : Minus;
          return (
            <li key={key}>
              <Icon data-bias={value} size={19} />
              {label}
              <span data-bias={value}>{value ?? '—'}</span>
            </li>
          );
        })}
      </ul>
      <button onClick={viewPlan} className="ledger-primary">
        {status === 'withheld' && <LockKeyhole size={15} />}
        {status === 'unlocked'
          ? 'View trade plan'
          : status === 'withheld'
            ? 'Why plan is withheld'
            : 'Review trade plan'}
        <ChevronRight size={16} />
      </button>
    </section>
  );
}
