# Forecast-to-Floor dashboard

The web UI for Forecast-to-Floor: overview, test-period forecast, model lab (backtests), staffing plans with a
what-if re-planner, the data, and the **Floor Analyst** chat panel (a LangGraph agent streamed over AG-UI).

## Stack

- Vite + React 19 + TypeScript (strict)
- Tailwind CSS v4 (`@tailwindcss/vite`) with CSS-variable design tokens for light and dark themes (`src/index.css`)
- Small local UI components (`src/components/ui`), lucide-react icons, Recharts charts (`src/components/charts`)
- Chat: `@assistant-ui/react` + `@assistant-ui/react-ag-ui` + `@ag-ui/client`, markdown via
  `@assistant-ui/react-markdown` and `remark-gfm` (`src/components/chat`)

## Layout

```
src/
  App.tsx                 shell: sidebar, top bar, page, chat panel
  pages/                  Overview, Forecast, ModelLab, Staffing, Data
  components/ui/          buttons, cards, controls, KPI tiles, states, toasts
  components/charts/      TimeChart, BarsChart, DailyHoursChart, shared tooltip/legend
  components/chat/        runtime (AG-UI), Thread, tool steps, tool-result visuals
  components/staffing/    cost bars, what-if result
  lib/api.ts              typed fetchers for the FastAPI endpoints
  lib/format.ts           pct / eur / int / date formatters
  lib/palette.ts          model-family and cost-component colours
```

## Scripts

```bash
npm ci              # install (or: make ui-install)
npm run dev         # dev server on :5173, proxies /api (or: make ui-dev)
npm run build       # typecheck + build into dist/ (or: make ui-build)
npm run check       # tsc --noEmit && eslint . && vitest run (or: make ui-check)
```

`npm run build` writes `frontend/dist`, which the FastAPI app serves at `/` (SPA fallback, `/assets` mounted), so
the production build talks to the API on the same origin with relative `/api` calls.

## Environment

| Variable          | Default                 | Used for                                         |
| ----------------- | ----------------------- | ------------------------------------------------ |
| `VITE_API_TARGET` | `http://localhost:8090` | Where the dev/preview server proxies `/api` to.  |

```bash
VITE_API_TARGET=http://localhost:8091 npm run dev
```

The chat keeps its thread id in `localStorage` and restores the conversation from `GET /api/threads/{id}` after a
reload; **New chat** starts a fresh thread. Staffing costs are synthetic assumptions.
