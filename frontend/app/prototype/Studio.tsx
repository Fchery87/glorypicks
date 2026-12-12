'use client';

import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { ChevronLeft, ChevronRight, Star, Trash2, X } from 'lucide-react';
import { Terminal } from './Terminal';
import { Radar } from './Radar';
import { Brief } from './Brief';
import { Bias, Coin, type Desk, Evidence, PlanButton, StyleToggle } from './Parts';
import { type Market, type Mode, markets, price, ticker } from './fixtures';

const variants = [
  { key: 'A', name: 'Terminal', theme: 'gp-a', View: Terminal },
  { key: 'B', name: 'Radar', theme: 'gp-b', View: Radar },
  { key: 'C', name: 'Brief', theme: 'gp-c', View: Brief },
  { key: 'D', name: 'Ledger', theme: 'gp-a gp-c gp-d', View: Terminal },
];
type Panel = Parameters<Desk['open']>[0];

function MarketList({
  desk,
  panel,
  close,
  radar,
}: {
  desk: Desk;
  panel: Panel;
  close: () => void;
  radar: boolean;
}) {
  const [query, setQuery] = useState('');
  const matches = markets.filter((m) =>
    `${ticker(m)} ${m.name}`.toLowerCase().includes(query.toLowerCase().trim())
  );
  const items =
    panel === 'Screener'
      ? matches.sort((a, b) => b[desk.mode].score - a[desk.mode].score)
      : matches;
  function choose(m: Market) {
    desk.pick(m);
    if (radar) desk.open('Signal details');
    else close();
    window.scrollTo(0, 0);
  }
  return (
    <>
      <input
        type="search"
        aria-label="Find market"
        placeholder="Search by symbol or name…"
        autoComplete="off"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && items.length) choose(items[0]);
        }}
      />
      {panel === 'Watchlist' && <p>Star a market to show it on your watchlist.</p>}
      {panel === 'Screener' && <StyleToggle desk={desk} />}
      {items.map((m) => (
        <div className="gp-option" key={m.id}>
          <button onClick={() => choose(m)}>
            <Coin m={m} />
            {ticker(m)}
            <Bias signal={m[desk.mode]} />
            {m[desk.mode].score}
          </button>
          <button
            aria-label={`Watch ${m.id}`}
            aria-pressed={desk.saved.includes(m)}
            onClick={() => desk.star(m)}
          >
            <Star size={16} fill={desk.saved.includes(m) ? 'currentColor' : 'none'} />
          </button>
        </div>
      ))}
      {!items.length && <p role="status">No sample markets found. Try BTC or Apple.</p>}
    </>
  );
}

function Plan({ desk }: { desk: Desk }) {
  const [agreed, setAgreed] = useState(false);
  const s = desk.market[desk.mode];
  return (
    <>
      <h3>
        {s.setup} · {s.status}
      </h3>
      {s.status !== 'Qualified' ? (
        <>
          <p>{s.reason}</p>
          <Evidence signal={s} />
        </>
      ) : agreed ? (
        <dl>
          {[
            ['Entry zone', s.entry],
            ['Invalidation', s.stop],
            ['Target', s.target],
          ].map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v} USD</dd>
            </div>
          ))}
        </dl>
      ) : (
        <>
          <p>
            These example levels are for educational analysis only, not financial advice. Confirm
            every level against your own risk plan.
          </p>
          <button className="gp-action" onClick={() => setAgreed(true)}>
            Acknowledge and view levels
          </button>
        </>
      )}
      <button className="gp-note-link" onClick={() => desk.open('Journal')}>
        Add journal note
      </button>
    </>
  );
}

export default function Studio() {
  const key = useSearchParams().get('variant') ?? 'D';
  const index = Math.max(
    0,
    variants.findIndex((variant) => variant.key === key)
  );
  const variant = variants[index];
  const [market, pick] = useState(markets[0]);
  const [mode, setMode] = useState<Mode>('Swing');
  const [saved, setSaved] = useState(markets.slice(0, 5));
  const [panel, show] = useState<Panel | null>(null);
  const [entries, setEntries] = useState<{ panel: Panel; text: string }[]>([]);
  const dialog = useRef<HTMLDialogElement>(null);
  const signal = market[mode];
  const star = (m: Market) =>
    setSaved((list) => (list.includes(m) ? list.filter((x) => x !== m) : [...list, m]));
  const desk = { market, pick, mode, setMode, saved, star, open: show };
  const close = () => dialog.current?.close();
  function cycle(step: number) {
    const url = new URL(location.href);
    const next = (index + step + variants.length) % variants.length;
    url.searchParams.set('variant', variants[next].key);
    window.history.replaceState(null, '', url);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    if (panel) {
      dialog.current?.showModal();
      dialog.current?.scrollTo(0, 0);
      const field = dialog.current?.querySelector<HTMLElement>('input[type=search], textarea');
      (field ?? dialog.current?.querySelector('h2'))?.focus();
    }
  }, [panel]);
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (
        panel ||
        document.querySelector('.gp-expanded') ||
        (e.target as HTMLElement).closest('input,textarea,select,[contenteditable]')
      )
        return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        show('Markets');
        return;
      }
      if (e.altKey || e.ctrlKey || e.shiftKey || e.metaKey) return;
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        e.preventDefault();
        cycle(e.key === 'ArrowRight' ? 1 : -1);
      }
    }
    document.addEventListener('keydown', keys);
    return () => document.removeEventListener('keydown', keys);
  }, [index, panel]);
  return (
    <div className={`gp-lab ${variant.theme}`}>
      <a className="gp-skip" href="#desk">
        Skip to dashboard
      </a>
      <variant.View desk={desk} />
      <nav className="gp-switch" aria-label="Prototype comparison">
        <button onClick={() => cycle(-1)} aria-label="Previous prototype">
          <ChevronLeft size={17} />
        </button>
        <span aria-live="polite">
          <b>{variant.key}</b>
          {variant.name}
        </span>
        <button onClick={() => cycle(1)} aria-label="Next prototype">
          <ChevronRight size={17} />
        </button>
      </nav>
      <dialog
        ref={dialog}
        onClose={() => show(null)}
        onClick={(e) => {
          if (e.target === dialog.current) close();
        }}
        aria-labelledby="gp-title"
      >
        <div key={panel}>
          <header>
            <h2 id="gp-title" tabIndex={-1}>
              {panel}
            </h2>
            <button aria-label="Close" onClick={close}>
              <X size={20} />
            </button>
          </header>
          <small>
            Sample data · {ticker(market)} · {mode}
          </small>
          {panel && ['Markets', 'Watchlist', 'Screener'].includes(panel) && (
            <MarketList panel={panel} desk={desk} close={close} radar={variant.View === Radar} />
          )}
          {panel === 'Signal details' && (
            <>
              <h3>
                {signal.setup} · {signal.score}/100
              </h3>
              <Bias signal={signal} />
              <p>{signal.note}</p>
              <Evidence signal={signal} />
              <PlanButton desk={desk} />
              <button className="gp-note-link" onClick={() => show('Alerts')}>
                Set price alert
              </button>
            </>
          )}
          {panel === 'Trade plan' && <Plan desk={desk} />}
          {(panel === 'Journal' || panel === 'Alerts') && (
            <>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget,
                    fields = new FormData(form);
                  const value = String(fields.get('value')).trim();
                  if (!value) return;
                  setEntries([
                    {
                      panel,
                      text: `${market.id} · ${panel === 'Alerts' ? `${fields.get('direction')} $${price(Number(value))}` : value}`,
                    },
                    ...entries,
                  ]);
                  form.reset();
                }}
              >
                {panel === 'Journal' ? (
                  <textarea
                    name="value"
                    aria-label="Journal note"
                    placeholder="What stood out about this setup?"
                    required
                  />
                ) : (
                  <>
                    <select name="direction" aria-label="Direction">
                      <option>Above</option>
                      <option>Below</option>
                    </select>
                    <input
                      name="value"
                      aria-label="Alert price in USD"
                      type="number"
                      step="0.01"
                      min="0.01"
                      defaultValue={market.price}
                      required
                    />
                  </>
                )}
                <button type="submit" className="gp-action">
                  {panel === 'Journal' ? 'Save note' : 'Add sample alert'}
                </button>
              </form>
              <p>
                Cleared on refresh.
                {panel === 'Alerts' ? ' Sample alerts do not send notifications.' : ''}
              </p>
              <div aria-live="polite">
                {entries
                  .filter((item) => item.panel === panel)
                  .map((item, i) => (
                    <div className="gp-option" key={i}>
                      {item.text}
                      <button
                        aria-label={`Delete ${item.text}`}
                        onClick={() => setEntries(entries.filter((x) => x !== item))}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  ))}
              </div>
            </>
          )}
        </div>
      </dialog>
    </div>
  );
}
