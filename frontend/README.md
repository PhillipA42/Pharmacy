# Pharmora frontend

React application powered by Vite.

## Run locally

```sh
npm install
npm run dev
```

Vite serves the app at `http://localhost:5173` and proxies `/api` requests to the Django API at `http://127.0.0.1:8000`.

The workspace dashboard signs in through `/api/auth/token/`, keeps the JWT session in browser storage, and loads workspace details, reports, orders, and the medication count from the authenticated backend endpoints. The selected workspace is sent in the `X-Pharmacy-ID` header. API base URL can be changed with `VITE_API_BASE_URL`.

Create a production build with `npm run build`.
