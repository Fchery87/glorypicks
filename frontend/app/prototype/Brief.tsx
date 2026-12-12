import { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Bell,
  BookOpen,
  ChartCandlestick,
  Search,
  Star,
} from 'lucide-react';
import { Bias, Brand, Change, Coin, type Desk, Evidence, PlanButton, StyleToggle } from './Parts';
import { markets, price, ticker } from './fixtures';
import { Chart, Spark } from './Chart';

export function Brief({ desk }: { desk: Desk }) {
  const { market: m, mode, pick, open, star, saved } = desk;
  const s = m[mode],
    index = markets.indexOf(m);
  const [detail, setDetail] = useState(false);
  const strip = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const row = strip.current;
    const item = row?.querySelector('[aria-pressed=true]');
    if (row && item) {
      const bounds = item.getBoundingClientRect();
      row.scrollLeft +=
        bounds.left - row.getBoundingClientRect().left - (row.clientWidth - bounds.width) / 2;
    }
  }, [m]);
  return (
    <main className="gp-brief" id="desk">
      <header>
        <Brand />
        <span className="gp-sample">Sample data</span>
        <nav>
          <button aria-label="Explore" onClick={() => open('Markets')}>
            <Search />
            <span>Explore</span>
          </button>
          <button aria-label="Journal" onClick={() => open('Journal')}>
            <BookOpen />
            <span>Journal</span>
          </button>
          <button aria-label="Alerts" onClick={() => open('Alerts')}>
            <Bell />
          </button>
        </nav>
      </header>
      <div className="brief-strip" ref={strip}>
        {markets.map((asset) => (
          <button key={asset.id} onClick={() => pick(asset)} aria-pressed={asset === m}>
            <Coin m={asset} />
            <span>
              {asset.id}
              <Change m={asset} />
            </span>
          </button>
        ))}
      </div>
      <div className="brief-index">
        <span>Setup brief &nbsp; / &nbsp; 0{index + 1} of 08</span>
        <StyleToggle desk={desk} />
        <button aria-label="Previous setup" onClick={() => pick(markets[(index + 7) % 8])}>
          <ArrowLeft />
        </button>
        <button aria-label="Next setup" onClick={() => pick(markets[(index + 1) % 8])}>
          <ArrowRight />
        </button>
      </div>
      <article>
        <div>
          <Bias signal={s} />
          <h1>
            {s.setup}
            <em>.</em>
          </h1>
          <p>{s.note}</p>
          <PlanButton desk={desk} />
          <button className="save-brief" aria-pressed={saved.includes(m)} onClick={() => star(m)}>
            <Star size={17} fill={saved.includes(m) ? 'currentColor' : 'none'} />
            {saved.includes(m) ? 'Watching' : 'Watch'}
          </button>
        </div>
        <section>
          <div className="brief-quote">
            <Coin m={m} />
            <h2>
              {ticker(m)}
              <small>${price(m.price)}</small>
            </h2>
            <Change m={m} />
            <button
              aria-label="Toggle detailed chart"
              aria-pressed={detail}
              onClick={() => setDetail(!detail)}
            >
              <ChartCandlestick />
            </button>
          </div>
          {detail ? (
            <Chart market={m} />
          ) : (
            <div className="brief-graph">
              <Spark market={m} />
            </div>
          )}
          <div className="brief-range">
            <span>24h low &nbsp; ${price(m.low)}</span>
            <span>High &nbsp; ${price(m.high)}</span>
          </div>
        </section>
      </article>
      <footer>
        <div>
          <h2>Signal strength</h2>
          <b>
            {s.score}
            <small>/100</small>
          </b>
        </div>
        <div>
          <h2>Evidence</h2>
          <Evidence signal={s} />
        </div>
        <div>
          <h2>Trade plan · {s.status}</h2>
          <p>
            {s.status === 'Qualified'
              ? 'All checks passed. Review the sample levels and invalidation point in the plan.'
              : s.reason}
          </p>
        </div>
      </footer>
    </main>
  );
}
