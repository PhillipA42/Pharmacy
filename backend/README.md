# Backend payment setup

## Pharmacy M-Pesa checkout

Each pharmacy owner configures their own Safaricom Daraja credentials under
**Dashboard → Storefront Design → M-Pesa checkout**. Credentials are encrypted
in the database using Django's `SECRET_KEY` and are never returned by the API.
Keep that key stable and protected; changing it makes saved merchant credentials
unreadable.

Set `MPESA_CALLBACK_URL` in the backend environment to the public HTTPS endpoint
that routes to this API:

```text
MPESA_CALLBACK_URL=https://api.example.com/api/payments/mpesa/callback/
```

The callback must be reachable by Safaricom. A localhost URL cannot receive
Daraja callbacks, so local checkout testing needs a secure public HTTPS tunnel.
Owners can save sandbox credentials before this URL is configured, but customers
will not see M-Pesa as a payment option until both the merchant account and
callback are ready.

Run database migrations after installing backend requirements:

```powershell
python manage.py migrate
```
