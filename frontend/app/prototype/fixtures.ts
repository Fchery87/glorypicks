// Hand-authored UI examples only. No provider, signal engine, or user store.
export type Mode = 'Swing' | 'Scalp';
export type Signal = {
  bias: 'Bullish' | 'Bearish' | 'Neutral';
  score: number;
  setup: string;
  evidence: string[];
  note: string;
} & (
  | { status: 'Qualified'; entry: string; stop: string; target: string }
  | { status: 'Withheld' | 'No setup'; reason: string }
);

const breakout: Signal = {
  bias: 'Bullish',
  score: 86,
  setup: 'Bullish continuation',
  evidence: ['Bullish break of structure', 'Sell-side liquidity swept', 'Fair value gap confirmed'],
  note: 'Price swept the prior low, then broke above the last swing high. The gap below price marks where buyers stepped in.',
  status: 'Qualified',
  entry: '66,980 – 67,120',
  stop: '66,620',
  target: '68,480',
};
const pullback: Signal = {
  bias: 'Bullish',
  score: 72,
  setup: 'Pullback in progress',
  evidence: ['Higher low formed', 'Bullish displacement', 'Retest pending'],
  note: 'Buyers have pushed above the range. Price has yet to revisit the breakout area.',
  status: 'Withheld',
  reason: 'The breakout has not been retested. A confirmed retest is required for this setup.',
};
const quiet: Signal = {
  bias: 'Neutral',
  score: 39,
  setup: 'Inside the range',
  evidence: ['Range intact', 'Mixed timeframe signals', 'No displacement'],
  note: 'Price is rotating between the same highs and lows. Neither side has taken control.',
  status: 'No setup',
  reason: 'No qualifying structure break. The signal remains neutral.',
};
const rejection: Signal = {
  bias: 'Bearish',
  score: 81,
  setup: 'Bearish reversal',
  evidence: ['Bearish structure shift', 'Buy-side liquidity swept', 'Supply zone respected'],
  note: 'Price briefly pushed above the prior high, then closed below support. The retest left a lower high.',
  status: 'Qualified',
  entry: '3,550 – 3,555',
  stop: '3,570',
  target: '3,505',
};
const weak: Signal = {
  bias: 'Bearish',
  score: 64,
  setup: 'Weak rejection',
  evidence: ['Lower high formed', 'Support broken', 'Insufficient reward'],
  note: 'Sellers broke support but the next demand zone is close. That leaves little room for continuation.',
  status: 'Withheld',
  reason: 'The next demand zone limits potential reward to 1.4R, below the 2R minimum.',
};

export const markets = [
  {
    id: 'BTC',
    name: 'Bitcoin',
    price: 67432.8,
    change: 2.34,
    high: 68124.5,
    low: 65580.2,
    volume: '$38.42B',
    Swing: breakout,
    Scalp: pullback,
  },
  {
    id: 'ETH',
    name: 'Ethereum',
    price: 3542.16,
    change: -1.28,
    high: 3612.5,
    low: 3502.65,
    volume: '$18.06B',
    Swing: rejection,
    Scalp: quiet,
  },
  {
    id: 'SOL',
    name: 'Solana',
    price: 148.32,
    change: 4.62,
    high: 151.03,
    low: 139.26,
    volume: '$3.28B',
    Swing: pullback,
    Scalp: {
      ...breakout,
      score: 88,
      entry: '147.20 – 147.50',
      stop: '146.20',
      target: '150.40',
    } as Signal,
  },
  {
    id: 'AAPL',
    name: 'Apple',
    price: 226.34,
    change: 0.87,
    high: 228.1,
    low: 222.72,
    volume: '$9.18B',
    Swing: quiet,
    Scalp: pullback,
  },
  {
    id: 'NVDA',
    name: 'NVIDIA',
    price: 138.85,
    change: 3.14,
    high: 139.4,
    low: 133.18,
    volume: '$23.10B',
    Swing: {
      ...breakout,
      score: 91,
      entry: '137.40 – 137.60',
      stop: '136.80',
      target: '139.60',
    } as Signal,
    Scalp: quiet,
  },
  {
    id: 'TSLA',
    name: 'Tesla',
    price: 248.42,
    change: -2.06,
    high: 255.75,
    low: 246.5,
    volume: '$14.24B',
    Swing: weak,
    Scalp: {
      ...rejection,
      score: 79,
      entry: '249.10 – 249.40',
      stop: '251.00',
      target: '244.80',
    } as Signal,
  },
  {
    id: 'MSFT',
    name: 'Microsoft',
    price: 428.2,
    change: 1.04,
    high: 430.11,
    low: 420.8,
    volume: '$8.04B',
    Swing: pullback,
    Scalp: quiet,
  },
  {
    id: 'AMZN',
    name: 'Amazon',
    price: 211.35,
    change: -0.68,
    high: 214.52,
    low: 210.19,
    volume: '$7.23B',
    Swing: quiet,
    Scalp: weak,
  },
];
export type Market = (typeof markets)[number];
export const ticker = (m: Market) => (['BTC', 'ETH', 'SOL'].includes(m.id) ? `${m.id}/USD` : m.id);
export const price = (x: number) =>
  x.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const pct = (m: Market) => `${m.change > 0 ? '+' : ''}${m.change.toFixed(2)}%`;
export const tone = (s: Signal) =>
  s.bias === 'Neutral' ? 'flat' : s.bias === 'Bullish' ? 'up' : 'down';
