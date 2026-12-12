# GloryPicks design system · Ledger

Ledger puts the selected market, price history and signal evidence on one spread. The desktop terminal, journal, settings and mobile views share the same type, color roles and controls.

## Theme contract

Tailwind 4 reads the `@theme` block in `app/globals.css`. Define tokens there, override them on `html.dark`, and consume them through semantic utilities or CSS variables. Keep layout rules in `app/ledger.css`. The chart reads computed colors from its host, so the canvas and HTML switch together without resetting zoom.

| CSS token (prefix `--color-`) | Light     | Dark      | Purpose                                       |
| ----------------------------- | --------- | --------- | --------------------------------------------- |
| `bg-primary`                  | `#f8f6ed` | `#0e1916` | Page and plot                                 |
| `bg-secondary`                | `#f0f0e5` | `#162620` | Signal sheet, filters, selected rows          |
| `bg-panel`                    | `#fffdf6` | `#192e26` | Dialogs and menus                             |
| `text-primary`                | `#142d25` | `#f5f1df` | Ink, headings and major rules                 |
| `text-secondary`              | `#515e54` | `#bfd0c5` | Captions and axes                             |
| `border-default`              | `#c8ccbf` | `#385147` | Dividers                                      |
| `accent-primary`              | `#aa391b` | `#ff996d` | Brand, current navigation, focus              |
| `accent-bullish`              | `#00724e` | `#65d5a0` | Bullish and rising                            |
| `accent-bearish`              | `#b13424` | `#ff8273` | Bearish and falling                           |
| `primary`                     | `#19382b` | `#c1e3cc` | Main action, paired with `primary-foreground` |

Light is the first-visit default. The masthead button switches to the opposite of the **resolved** theme. Settings → Display also offers System, which follows device changes. Both write `preferences.display.theme` via `setPreferences`. Keep the pre-paint script in `app/layout.tsx` and `ThemeController` in agreement. Never read local storage while rendering server markup.

## Composition

- Use a 92% page width capped at 1640px. A 2px ink rule anchors the masthead. The active destination gets a rust underline and `aria-current`.
- Desktop: plot on the left, signal strength and three timeframe readings on the right. Align watchlist and session timeline beneath them. Use a 20px gutter and 1px rules between rows.
- At 1030px, collapse chart intervals into a select. At 840px, stack sections in chart-first order. At 700px, move navigation to its own line. Keep search, alerts, theme and settings within reach.
- Use square corners on panels, buttons, inputs, switches, badges and dialogs. Reserve circles for instrument marks, status dots and gauges. Separate sections with ink rules, not shadows or glow.

## Type and interaction

- Georgia: wordmark, main quote, section headings and gauge. Use regular weight, tight tracking and an italic directional label. DM Sans: navigation, controls and prose. JetBrains Mono: numeric columns, scale labels and uppercase 11px captions. Use tabular figures.
- Use `components/ui` primitives. Keep one primary action per section. Use a visible keyboard focus ring, `aria-pressed` for toggles, accessible names for icon controls and a close action for dialogs. Respect reduced motion.
- On narrow screens retain market, last price and signal first. State the active interval on statistics. Pair direction colors with text or icons. Missing data is an em dash; Neutral is a backend result.
- Surface demo and synthetic provenance independently of connection status. Use server signal strength, breakdown, rationale and plan state. Gate actionable levels and sizing behind the unlocked plan and acknowledgement. Keep explanatory analysis available when withheld.
- Check light, dark and device changes on Terminal, Journal and Settings. Check reload, empty watchlists, search, unavailable data, and a withheld plan. Prototype fixtures under `app/prototype` are for development only.
