import {
  ArrowDownRight,
  ArrowUpRight,
  Check,
  ChevronRight,
  CircleDashed,
  LockKeyhole,
  Minus,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { type Market, type Mode, type Signal, pct, tone } from './fixtures';

export type Desk = {
  market: Market;
  mode: Mode;
  pick: (m: Market) => void;
  setMode: (mode: Mode) => void;
  saved: Market[];
  star: (m: Market) => void;
  open: (
    panel:
      'Markets' | 'Watchlist' | 'Journal' | 'Alerts' | 'Trade plan' | 'Signal details' | 'Screener'
  ) => void;
};

export function Brand() {
  return (
    <div className="gp-brand">
      <svg viewBox="0 0 42 36" width="37" height="32" fill="currentColor" aria-hidden="true">
        <path d="M0 32 10 14h8L8 32zm12 0L28 4h9L21 32zm13 0 8-14h8l-8 14z" />
      </svg>
      GloryPicks
    </div>
  );
}

const marks: Record<string, React.ReactNode> = {
  BTC: (
    <g transform="rotate(14 16 16)">
      <path
        fill="white"
        d="M10 8h3V5h2v3h2V5h2v3c6 1 6 7 2 8 5 1 4 8-2 8v3h-2v-3h-2v3h-2v-3H9v-2h1c1 0 1-.2 1-1V11q0-1-2-1V8zm5 2.5V15c6 0 6-4.5 0-4.5m0 6.5v4.6c7 .5 7-5 0-4.6"
        fillRule="evenodd"
      />
    </g>
  ),
  ETH: (
    <>
      <path d="m16 4 7 12-7 4-7-4zm0 18 7-4-7 10-7-10z" fill="#fff" />
      <path d="M16 4v16l7-4zm0 18v6l7-10z" fill="#b4c4fc" />
    </>
  ),
  SOL: (
    <>
      <path d="M10 8h15l-3 4H7z" fill="#59ebc2" />
      <path d="M7 14h15l3 4H10z" fill="#6aa0ef" />
      <path d="M10 20h15l-3 4H7z" fill="#b177fe" />
    </>
  ),
  AAPL: (
    <path
      fill="#15171b"
      d="M19 8q-1 1-3 1 0-4 5-5 0 2-2 4m4 10q0 2 3 3-3 7-6 6-4-2-7 0-4 1-7-8-2-12 8-9 2 1 4 0 5-2 8 2-4 2-3 6"
    />
  ),
  TSLA: (
    <path
      fill="white"
      d="M5 8Q16 4 27 8l-.5 1.5Q16 6 5.5 9.5zm1 3q4-2 8-2l2 3 2-3q4 0 8 2l-4 3q0-2-4-2l-2 16-2-16q-4 0-4 2z"
    />
  ),
  NVDA: (
    <path
      fill="white"
      d="M5 16Q15 6 27 15q-10 13-19 1 8-7 15 0-5 7-11 0 4-3 7 0-1 3-4 0 2 5 6 0-4-4-11 0 7 8 15-1Q16 9 5 16M14 8h13v16H14z"
      fillRule="evenodd"
    />
  ),
  MSFT: <path d="M7 7h8v8H7zm10 0h8v8h-8zM7 17h8v8H7zm10 0h8v8h-8z" fill="white" />,
  AMZN: <path d="M5 17Q18 24 26 15M21 14h6l-1 5" fill="none" stroke="#ffb43d" strokeWidth="2" />,
};
export function Coin({ m }: { m: Market }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={`gp-coin ${m.id}`}>
      {marks[m.id]}
    </svg>
  );
}

export function Change({ m }: { m: Market }) {
  const Icon = m.change > 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={`gp-change ${m.change > 0 ? 'up' : 'down'}`}>
      <Icon size={16} />
      {pct(m)}
    </span>
  );
}

export function StyleToggle({ desk }: { desk: Desk }) {
  return (
    <div className="gp-style" role="group" aria-label="Signal style">
      {(['Swing', 'Scalp'] as const).map((s) => (
        <button key={s} onClick={() => desk.setMode(s)} aria-pressed={desk.mode === s}>
          {s}
        </button>
      ))}
    </div>
  );
}

export function Bias({ signal: s }: { signal: Signal }) {
  const Icon = s.bias === 'Bullish' ? TrendingUp : s.bias === 'Bearish' ? TrendingDown : Minus;
  return (
    <span className={`gp-bias ${tone(s)}`}>
      <Icon size={17} />
      {s.bias}
    </span>
  );
}

export function Evidence({ signal: s }: { signal: Signal }) {
  return (
    <ul className="gp-evidence">
      {s.evidence.map((text, i) => (
        <li key={text}>
          {s.status === 'No setup' || (i === 2 && s.status === 'Withheld') ? (
            <CircleDashed size={16} />
          ) : (
            <Check className="up" size={16} />
          )}
          {text}
        </li>
      ))}
    </ul>
  );
}

export function PlanButton({ desk }: { desk: Desk }) {
  const s = desk.market[desk.mode];
  return (
    <button className="gp-action" onClick={() => desk.open('Trade plan')}>
      {s.status === 'Qualified' ? (
        'View trade plan'
      ) : (
        <>
          <LockKeyhole size={15} />
          {s.status === 'Withheld' ? 'Plan withheld' : 'No setup'}
        </>
      )}
      <ChevronRight size={16} />
    </button>
  );
}
