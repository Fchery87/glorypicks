import { useState } from 'react';
import { ChartCandlestick, ChartNoAxesCombined, Layers, Maximize, Minimize } from 'lucide-react';
import { type Market, markets, price, ticker } from './fixtures';

const intervals = ['5m', '15m', '1H', '4H', '1D'];
const shape = [
  28, 23, 26, 16, 19, 10, 17, 14, 30, 34, 29, 39, 47, 44, 55, 50, 53, 43, 39, 34, 41, 38, 51, 58,
  66, 61, 72, 78, 73, 80, 68, 65, 58, 62, 54, 60, 74, 70, 83, 90, 82, 86, 79, 81, 75, 78,
];

// Reproducible sample geometry, with a different trace per market and interval.
function trace(m: Market, frame: number) {
  const seed = markets.indexOf(m) * 71 + (frame - 2) * 17;
  // Quantize trig output so SSR and browser math libraries agree on SVG attributes.
  const noise = (i: number) =>
    Number((Math.abs(Math.sin(seed * 17.35 + i * 8.227) * 43758.5453) % 1).toFixed(5));
  const axis = (i: number) => {
    const position = i / 2;
    const a = shape[Math.floor(position)],
      b = shape[Math.ceil(position)];
    const trend =
      (a + b) / 2 + (seed ? 15 * Math.sin(i / 6 + seed) + 8 * Math.sin(i / 2 + seed) : 0);
    return Number(((m.change > 0 ? trend : 100 - trend) + (noise(i) - 0.5) * 9).toFixed(4));
  };
  const factor = ((m.high - m.low) * [0.22, 0.37, 0.76, 1.52, 3.8][frame]) / 100;
  const quote = (i: number) => m.price + (axis(i) - axis(90)) * factor;
  return Array.from({ length: 90 }, (_, i) => {
    const open = quote(i),
      close = quote(i + 1);
    return {
      open,
      close,
      high: Math.max(open, close) + factor * (1 + noise(170 + i) * 4),
      low: Math.min(open, close) - factor * (1 + noise(270 + i) * 4),
      volume: 3 + noise(180 + i) * 17 + (Math.abs(open - close) / factor) * 1.6,
    };
  });
}

export function Spark({ market }: { market: Market }) {
  const values = trace(market, 2)
    .filter((_, i) => i % 2 === 1)
    .map((d) => d.close);
  const min = Math.min(...values),
    range = Math.max(...values) - min;
  const line = values.map((p, i) => `${i * 2},${27 - ((p - min) * 25) / range}`).join(' ');
  return (
    <svg
      className={`gp-spark ${market.change > 0 ? 'up' : 'down'}`}
      viewBox="0 0 88 30"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <polyline
        points={line}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

function timeLabel(frame: number, i: number) {
  const date = new Date(
    Date.UTC(2026, 5, 16, 14) - (89 - i) * [5, 15, 60, 240, 1440][frame] * 60000
  );
  return frame < 2
    ? date.toISOString().slice(11, 16)
    : date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }) +
        (frame === 2 ? ` ${date.getUTCHours()}h` : '');
}

function Plot({
  market,
  frame,
  candles,
  layers,
}: {
  market: Market;
  frame: number;
  candles: boolean;
  layers: boolean;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const bars = trace(market, frame);
  const min = Math.min(...bars.map((d) => d.low)),
    max = Math.max(...bars.map((d) => d.high));
  const raw = (max - min) / 5,
    power = 10 ** Math.floor(Math.log10(raw));
  const step = (Math.ceil((raw / power) * 2) * power) / 2;
  const top = Math.ceil(max / step) * step;
  const y = (v: number) => 13 + ((top - v) / step) * 49;
  const x = (i: number) => i * 10 + 6;
  const last = y(market.price);
  const selected = hover === null ? null : bars[hover];
  const line = bars.map((bar, i) => `${x(i)},${y(bar.close)}`).join(' ');
  const showMap = layers && market.id === 'BTC' && frame === 2;
  const gap = showMap ? y(bars[70].low) : y(bars[61].low);
  return (
    <div
      className="gp-plot"
      role="img"
      aria-label={`${ticker(market)} ${intervals[frame]} sample ${candles ? 'candlestick' : 'line'} chart. Last price ${price(market.price)} USD.`}
      onPointerMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        setHover(
          Math.min(89, Math.max(0, Math.floor(((e.clientX - rect.left) / rect.width) * 97)))
        );
      }}
      onPointerLeave={() => setHover(null)}
    >
      <svg viewBox="0 0 970 360" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="gp-area" x2="0" y2="1">
            <stop stopColor="currentColor" stopOpacity=".38" />
            <stop offset="1" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
        </defs>
        {Array.from({ length: 7 }, (_, i) => (
          <path
            key={i}
            d={`M0 ${13 + i * 49}H970 M${x(i * 14 + 3)} 0V360`}
            stroke="var(--grid)"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        {layers && (
          <g color="var(--accent)">
            <rect
              x={showMap ? 696 : 606}
              width={showMap ? 274 : 364}
              y={gap}
              height="23"
              fill="currentColor"
              opacity=".14"
            />
            <path
              d={`M${showMap ? 696 : 606} ${gap}H970 m0 23H${showMap ? 696 : 606}`}
              stroke="currentColor"
              opacity=".55"
              strokeDasharray="4 4"
            />
            {showMap && (
              <path
                d={`M287 ${y(bars[28].high)}H469`}
                stroke="currentColor"
                strokeDasharray="5 3"
              />
            )}
          </g>
        )}
        {bars.map(({ open, close, high, low, volume }, i) => (
          <g key={i} color={close > open ? 'var(--up)' : 'var(--down)'}>
            {candles && (
              <>
                <path d={`M${x(i)} ${y(high)}V${y(low)}`} stroke="currentColor" strokeWidth="1.3" />
                <rect
                  x={x(i) - 3.4}
                  y={y(Math.max(open, close))}
                  width="6.8"
                  height={Math.max(1.7, Math.abs(y(open) - y(close)))}
                  rx=".8"
                  fill="currentColor"
                />
              </>
            )}
            <rect
              x={x(i) - 3.5}
              width="7"
              y={360 - volume * 1.45}
              height={volume * 1.45}
              fill="currentColor"
              opacity=".36"
            />
          </g>
        ))}
        {!candles && (
          <>
            <polygon points={`6,360 ${line} 896,360`} fill="url(#gp-area)" />
            <polyline
              points={line}
              stroke="currentColor"
              strokeWidth="2"
              fill="none"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
            />
          </>
        )}
        <path
          d={`M0 ${last}H970`}
          stroke={market.change > 0 ? 'var(--up)' : 'var(--down)'}
          strokeDasharray="4 4"
          opacity=".85"
        />
        {selected && hover !== null && (
          <path
            d={`M${x(hover)} 0V360 M0 ${y(selected.close)}H970`}
            stroke="var(--muted)"
            strokeDasharray="4 4"
          />
        )}
      </svg>
      {Array.from({ length: 7 }, (_, i) => (
        <div key={i}>
          {Math.abs(13 + i * 49 - last) > 34 && (
            <span className="axis" style={{ top: `${(13 + i * 49) / 3.6}%` }}>
              {price(top - step * i)}
            </span>
          )}
          <span className="dates" style={{ left: `${x(i * 14 + 3) / 9.7}%` }}>
            {timeLabel(frame, i * 14 + 3)}
          </span>
        </div>
      ))}
      {layers && (
        <span className="zone" style={{ top: `${(gap + 11.5) / 3.6}%` }}>
          {market.change > 0 ? 'FVG' : 'Supply'}
        </span>
      )}
      {showMap && (
        <span className="bos" style={{ top: `${y(bars[28].high) / 3.6}%` }}>
          BOS
        </span>
      )}
      <strong
        className={`axis last ${market.change > 0 ? 'up' : 'down'}`}
        style={{ top: `${last / 3.6}%` }}
      >
        {price(market.price)}
      </strong>
      {selected && hover !== null && (
        <div className="readout" style={hover < 45 ? { right: 4 } : { left: 4 }}>
          {timeLabel(frame, hover)} UTC
          <br />O {price(selected.open)} · H {price(selected.high)}
          <br />L {price(selected.low)} · C {price(selected.close)}
        </div>
      )}
    </div>
  );
}

export function Chart({ market }: { market: Market }) {
  const [frame, setFrame] = useState(2);
  const [candles, setCandles] = useState(true);
  const [layers, setLayers] = useState(true);
  const [full, setFull] = useState(false);
  return (
    <div
      className={full ? 'gp-chart gp-expanded' : 'gp-chart'}
      onKeyDown={(e) => {
        if (e.key === 'Escape') setFull(false);
      }}
    >
      {full && (
        <h2>
          {ticker(market)} · ${price(market.price)} <small>Sample data</small>
        </h2>
      )}
      <div className="gp-toolbar">
        {intervals.map((t, i) => (
          <button key={t} aria-pressed={i === frame} onClick={() => setFrame(i)}>
            {t}
          </button>
        ))}
        <i />
        <button aria-label="Candlesticks" aria-pressed={candles} onClick={() => setCandles(true)}>
          <ChartCandlestick size={17} />
        </button>
        <button aria-label="Line chart" aria-pressed={!candles} onClick={() => setCandles(false)}>
          <ChartNoAxesCombined size={17} />
        </button>
        <button
          aria-label="ICT map"
          className="layers"
          aria-pressed={layers}
          onClick={() => setLayers(!layers)}
        >
          <Layers size={15} />
          <span>ICT Map</span>
        </button>
        <button
          aria-label={full ? 'Collapse chart' : 'Expand chart'}
          onClick={() => setFull(!full)}
        >
          {full ? <Minimize size={16} /> : <Maximize size={16} />}
        </button>
      </div>
      <Plot market={market} frame={frame} layers={layers} candles={candles} />
    </div>
  );
}
