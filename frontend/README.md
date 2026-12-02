# Pharmora frontend

React application powered by Vite.

## Run locally

```sh
npm install
npm run dev
```

Vite serves the app at `http://localhost:5173` and proxies `/api` requests to the Django API at `http://127.0.0.1:8000`.

The React app provides a public landing and pharmacy registration flow at `/`, platform administration at `/admin`, the pharmacy workspace at `/dashboard`, and pharmacy storefronts at `/store/<slug>`.

The workspace dashboard signs in through `/api/auth/token/`, keeps the JWT session in browser storage, and loads workspace details, reports, orders, products, stock, customers, staff, suppliers, and storefront settings from the authenticated backend endpoints. The selected workspace is sent in the `X-Pharmacy-ID` header. Customer storefronts load their branding and catalog from the public storefront API and submit checkout, customer-account, and prescription requests to the backend. API base URL can be changed with `VITE_API_BASE_URL`.

The backend does not currently expose subscription plans, billing, or subscription records, so registration cannot yet subscribe a pharmacy and platform administration cannot manage subscriptions. Storefront domains can be mapped by a platform administrator; custom domains also need DNS/proxy routing and inclusion in Django's `ALLOWED_HOSTS` in the deployment environment.

Create a production build with `npm run build`.
