import {
  Activity,
  Bell,
  BellPlus,
  BookOpen,
  ChartCandlestick,
  ChevronDown,
  ChevronRight,
  Clock3,
  Plus,
  Radar,
  Search,
  Star,
  Zap,
} from 'lucide-react';
import { Chart, Spark } from './Chart';
import { ThemeToggle } from '@/components/ThemeToggle';
import { type Desk, Brand, Coin, StyleToggle, Change, Evidence, PlanButton } from './Parts';
import { price, ticker, tone } from './fixtures';

function Gauge({ desk }: { desk: Desk }) {
  const s = desk.market[desk.mode];
  return (
    <div className={`gp-gauge ${tone(s)}`}>
      <svg viewBox="0 0 240 136" aria-hidden="true">
        <defs>
          <linearGradient id="meter" x1="0" x2="1">
            <stop stopColor="var(--meter-start, #8766ff)" />
            <stop offset=".48" stopColor="var(--meter-mid, #b5a3ff)" />
            <stop offset="1" stopColor="currentColor" />
          </linearGradient>
        </defs>
        <path
          d="M16 119 A104 104 0 0 1 224 119"
          stroke="var(--rule)"
          fill="none"
          strokeWidth="15"
          pathLength="100"
          strokeDasharray="1.4 0.6"
        />
        <path
          d="M16 119 A104 104 0 0 1 224 119"
          stroke="url(#meter)"
          fill="none"
          strokeWidth="15"
          pathLength="100"
          strokeDasharray={`1.4 0.6 `.repeat(Math.round(s.score / 2)) + '0 100'}
        />
        <g transform={`rotate(${s.score * 1.8} 120 119)`}>
          <path d="M34 119l9-4v8z" fill="currentColor" />
        </g>
        <text
          x="120"
          y="95"
          fontSize="53"
          fontWeight="600"
          letterSpacing="-3"
          fill="var(--ink)"
          textAnchor="middle"
        >
          {s.score}
        </text>
        <text x="120" y="115" fontSize="12" fill="var(--muted)" textAnchor="middle">
          out of 100
        </text>
      </svg>
      <span>{s.bias}</span>
    </div>
  );
}

function Sessions() {
  return (
    <section className="gp-card gp-sessions">
      <h2>
        <Clock3 />
        Market sessions<small>14:00 UTC</small>
      </h2>
      <div className="schedule">
        {['Tokyo', 'London', 'New York'].map((city, i) => (
          <div key={city}>
            <span>{city}</span>
            <div
              className="track"
              title={['00:00 – 09:00 UTC', '07:00 – 16:00 UTC', '12:00 – 21:00 UTC'][i]}
            >
              <i style={{ left: `${([0, 7, 12][i] * 100) / 24}%` }} />
            </div>
          </div>
        ))}
        <div>
          <span />
          <div className="hours">
            {['00', '06', '12', '18', '24'].map((h) => (
              <small key={h}>{h}</small>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

export function Terminal({ desk }: { desk: Desk }) {
  const { market: m, mode, open, saved, pick, star } = desk;
  const s = m[mode];
  return (
    <>
      <header className="gp-top">
        <div>
          <Brand />
          <nav>
            <span>
              <ChartCandlestick />
              Terminal
            </span>
            <button onClick={() => open('Screener')}>
              <Radar />
              Screener
            </button>
            <button onClick={() => open('Journal')}>
              <BookOpen />
              Journal
            </button>
          </nav>
          <button className="gp-search" onClick={() => open('Markets')} aria-label="Search markets">
            <Search />
            <span>Search markets…</span>
            <kbd>⌘ K</kbd>
          </button>
          <button className="gp-bell" aria-label="Alerts" onClick={() => open('Alerts')}>
            <Bell />
          </button>
          <ThemeToggle />
          <span className="gp-sample">Sample data</span>
        </div>
      </header>
      <main id="desk" className="gp-terminal">
        <section className="gp-card gp-price">
          <div className="gp-quote">
            <div>
              <h1>
                <button onClick={() => open('Markets')}>
                  <Coin m={m} />
                  {ticker(m)}
                  <ChevronDown size={16} />
                </button>
                <button
                  className="favorite"
                  aria-label="Watch market"
                  aria-pressed={saved.includes(m)}
                  onClick={() => star(m)}
                >
                  <Star size={16} fill={saved.includes(m) ? 'currentColor' : 'none'} />
                </button>
              </h1>
              <div className="price-line">
                <b>${price(m.price)}</b>
                <Change m={m} />
              </div>
            </div>
            <dl>
              {[
                ['24h high', price(m.high)],
                ['24h low', price(m.low)],
                ['24h volume', m.volume],
              ].map(([label, v]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <button
              className="gp-alert"
              aria-label="Set price alert"
              onClick={() => open('Alerts')}
            >
              <BellPlus size={17} />
              <span>Set alert</span>
            </button>
          </div>
          <Chart market={m} />
        </section>
        <section className="gp-card gp-signal">
          <h2>
            <Zap />
            Signal strength
            <StyleToggle desk={desk} />
          </h2>
          <Gauge desk={desk} />
          <button className="gp-details" onClick={() => open('Signal details')}>
            ICT confluence
            <ChevronRight size={16} />
          </button>
          <Evidence signal={s} />
          <PlanButton desk={desk} />
        </section>
        <section className="gp-card gp-watch">
          <h2>
            <Activity />
            Watchlist
            <button aria-label="Manage watchlist" onClick={() => open('Watchlist')}>
              <Plus size={18} />
            </button>
          </h2>
          <div className="gp-watch-row gp-head">
            <span>Market</span>
            <span>Last price</span>
            <span>24h change</span>
            <span>Trend</span>
            <span>Signal</span>
          </div>
          {saved.map((item) => (
            <button
              className="gp-watch-row"
              key={item.id}
              onClick={() => {
                pick(item);
                window.scrollTo(0, 0);
              }}
              aria-pressed={m === item}
            >
              <b>
                <Coin m={item} />
                {ticker(item)}
              </b>
              <span>${price(item.price)}</span>
              <Change m={item} />
              <Spark market={item} />
              <span className={tone(item[mode])}>{item[mode].bias}</span>
            </button>
          ))}
          {!saved.length && (
            <button className="gp-empty" onClick={() => open('Watchlist')}>
              Add markets to your watchlist
            </button>
          )}
        </section>
        <Sessions />
      </main>
    </>
  );
}
