import { useState } from 'react';
import {
  ArrowDownWideNarrow,
  ArrowUpRight,
  Bell,
  BookOpen,
  Radar as RadarIcon,
  Search,
  Star,
} from 'lucide-react';
import { Bias, Brand, Change, Coin, type Desk, StyleToggle } from './Parts';
import { markets, price, ticker } from './fixtures';
import { Spark } from './Chart';

function Waves() {
  return (
    <svg viewBox="0 0 760 240" className="waves" preserveAspectRatio="none" aria-hidden="true">
      {Array.from({ length: 47 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${210 + i * 2} C200 ${210 - i * 6} 232 ${280 + i * 2} 390 ${123 + i * 3} S590 ${60 + i * 6} 775 ${-55 + i * 5}`}
          stroke="white"
          strokeOpacity={0.25 + i / 100}
          strokeWidth="1"
          fill="none"
        />
      ))}
    </svg>
  );
}

export function Radar({ desk }: { desk: Desk }) {
  const { mode, open, pick, saved } = desk;
  const [filter, setFilter] = useState('All markets');
  const [order, setOrder] = useState('Strength');
  const rows = markets
    .filter(
      (m) =>
        filter === 'All markets' ||
        filter === m[mode].bias ||
        filter === m[mode].status ||
        (filter === 'Starred' && saved.includes(m))
    )
    .sort((a, b) =>
      order === 'Strength'
        ? b[mode].score - a[mode].score
        : order === 'Change'
          ? b.change - a.change
          : a.id.localeCompare(b.id)
    );
  return (
    <div className="gp-radar">
      <aside>
        <Brand />
        <nav>
          <span>
            <RadarIcon />
            Signal radar
          </span>
          <button onClick={() => open('Markets')}>
            <Search />
            Explore
          </button>
          <button onClick={() => open('Watchlist')}>
            <Star />
            Watchlist
          </button>
          <button onClick={() => open('Alerts')}>
            <Bell />
            Alerts
          </button>
          <button onClick={() => open('Journal')}>
            <BookOpen />
            Journal
          </button>
        </nav>
        <span className="gp-sample">Sample data</span>
      </aside>
      <main id="desk">
        <header>
          <Waves />
          <span>Market overview &nbsp; / &nbsp; 16 Jun 2026</span>
          <h1>Signal radar</h1>
          <p>
            {markets.filter((m) => m[mode].status === 'Qualified').length} qualified plans across{' '}
            {markets.length} markets
          </p>
        </header>
        <div className="gp-radar-title">
          <h2>Ranked signals</h2>
          <StyleToggle desk={desk} />
        </div>
        <div className="gp-filters">
          {['All markets', 'Bullish', 'Bearish', 'Neutral', 'Qualified', 'Starred'].map((f) => (
            <button key={f} onClick={() => setFilter(f)} aria-pressed={f === filter}>
              {f}
            </button>
          ))}
          <label>
            <ArrowDownWideNarrow size={16} />
            <select aria-label="Sort by" value={order} onChange={(e) => setOrder(e.target.value)}>
              <option>Strength</option>
              <option>Change</option>
              <option>Symbol</option>
            </select>
          </label>
        </div>
        <div className="radar-row gp-head">
          <span>Asset</span>
          <span>Last price</span>
          <span>24h</span>
          <span>Trend</span>
          <span>Bias</span>
          <span>Strength</span>
          <span>Trade plan</span>
        </div>
        {rows.map((m) => (
          <button
            key={m.id}
            className="radar-row"
            onClick={() => {
              pick(m);
              open('Signal details');
            }}
          >
            <b>
              <Coin m={m} />
              <span>
                {ticker(m)}
                <small>{m.name}</small>
              </span>
            </b>
            <span>${price(m.price)}</span>
            <Change m={m} />
            <Spark market={m} />
            <Bias signal={m[mode]} />
            <span className="rank">
              <i>
                <i style={{ width: `${m[mode].score}%` }} />
              </i>
              {m[mode].score}
            </span>
            <span>{m[mode].status}</span>
            <ArrowUpRight size={17} />
          </button>
        ))}
        {!rows.length && (
          <button className="gp-empty" onClick={() => open('Watchlist')}>
            Your watchlist is empty. Choose markets
          </button>
        )}
      </main>
    </div>
  );
}
