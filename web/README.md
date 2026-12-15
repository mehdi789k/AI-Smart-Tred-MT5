# Dashboard (web)

React + TypeScript + Vite + Tailwind dashboard shell for the paper-trading
project. Frontend-only: no live trading and no secrets in the browser.

## Commands

```bash
npm install
npm run dev       # http://localhost:5173, proxies /api to http://127.0.0.1:8000
npm run build     # tsc --noEmit && vite build
npm test          # vitest run (2 smoke tests with mocked API)
npm run typecheck
```

Override the API origin with `VITE_API_BASE_URL` (defaults to `/api`).

## Expected API contract

The shell calls:

- `POST /api/auth/login` with `{ "username": ..., "password": ... }`
  → `{ "token": ..., "user": { "username": ..., "role": ... } }`
- `GET /api/auth/me` → `{ "username": ..., "role": ... }`

The token is kept in `localStorage` and sent as `Bearer`; `credentials:
"include"` is also used so a future httpOnly cookie can work. The smoke tests
mock these endpoints; the backend auth routes are not implemented yet, so a
real run requires adding them (or a reverse-proxy stub).