# WineLM v2 Launch Checklist & Operations Runbook

> Reference checklist for shipping WineLM v1.0 (Phases 0–5 of `WINELM_V2_SPEC.md`) to TestFlight and the Apple App Store.

---

## 1. Infrastructure & External Services Pre-Flight

- [ ] **Supabase (EU region)**
  - Create EU project (`eu-central-1` / Frankfurt); upgrade to **Pro** ($25/mo) before public launch so the DB never pauses and gets daily backups.
  - Run Alembic migrations against the Supabase Postgres database:
    ```bash
    DATABASE_URL="<supabase-session-or-direct-url>" alembic upgrade head
    ```
  - Enable **Sign in with Apple** provider and **Email OTP** provider in Supabase Auth; configure custom SMTP (Resend/Postmark) for reliable OTP delivery.
  - Create private Storage bucket `wine-photos` (non-public; access strictly via signed URLs).
- [ ] **Google Cloud / Gemini API (Paid Billing)**
  - Enable Cloud Billing on the Gemini project and rotate `GEMINI_API_KEY` (required by Google's terms for EEA/CH/UK users and to prevent submitted label photos from being used for model training).
  - Set budget alerts at €50 / €100 / €200 in Google Cloud Billing.
- [ ] **Render (Frankfurt, EU)**
  - Upgrade `winelm-api` from `free` to `starter` (always-on, no cold starts) matching `render.yaml`.
  - Populate all `sync: false` secrets in Render dashboard (see `.env.example`).
  - Upload Apple `.p8` key via Render Secret Files or `APPLE_PRIVATE_KEY` env var.
  - Generate `APPLE_REFRESH_TOKEN_ENC_KEY` with:
    ```bash
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ```
- [ ] **RevenueCat + App Store Connect IAP**
  - Create Subscription Group `WineLM Plus` in App Store Connect:
    - `winelm_plus_monthly` (€4.99 / month)
    - `winelm_plus_annual` (€29.99 / year, 7-day free introductory trial)
  - Connect App Store Connect shared secret / App Store Server API key in RevenueCat.
  - Create RevenueCat entitlement `plus` attached to both products, and default Offering with `$rc_annual` and `$rc_monthly`.
  - Configure RevenueCat Webhook URL: `https://winelm-api.onrender.com/api/v1/billing/webhooks/revenuecat` with `Authorization: Bearer <REVENUECAT_WEBHOOK_AUTH>`.
- [ ] **Observability**
  - Create Sentry projects for backend (`SENTRY_DSN`, `send_default_pii=false`) and mobile.
  - Create TelemetryDeck app and set `VITE_TELEMETRYDECK_APP_ID` in mobile production build env.
  - Schedule uptime probe on `GET /healthz` + weekly run of `python scripts/synthetic_check.py --base-url https://winelm-api.onrender.com`.

---

## 2. App Store Connect & Apple App Review Checklist (§11.5)

- [ ] **Guideline 3.1.2 (Subscriptions)**: Paywall shows auto-renewal disclosure, local StoreKit prices, trial duration, cancel-anytime note, **Restore Purchases**, and working links to `/terms` and `/privacy`.
- [ ] **Guideline 4.8 (Login)**: Sign in with Apple is offered prominently alongside Email OTP; guest mode allows 3 trial scans without signing in.
- [ ] **Guideline 5.1.1(v) (Account Deletion)**: Verified in-app deletion at **Me → Delete account** deletes DB rows, deletes Supabase user, and revokes Sign in with Apple refresh token.
- [ ] **Guideline 5.1.2(i) (Third-Party AI Consent)**: Onboarding (`consent_v2`) explicitly names **Google's Gemini API** and requires affirmative consent before the first scan; toggle at **Me → AI label reading** allows revoking anytime.
- [ ] **Guideline 1.4.3 (Alcohol)**: Legal drinking age gate in onboarding; age rating questionnaire answered honestly (alcohol references); zero alcohol sales, zero ads, zero drinking streaks/leaderboards; `"Enjoy responsibly."` footer in Me & share cards.
- [ ] **App Privacy Nutrition Labels**: Match `mobile/ios/App/App/PrivacyInfo.xcprivacy` (`NSPrivacyTracking = false`, Photos/DeviceID/ProductInteraction not linked, Email/PurchaseHistory linked for app functionality only).
- [ ] **EU DSA Trader Status**: Declare trader status in App Store Connect (required for EU App Store distribution).
- [ ] **TestFlight Sandbox Matrix (§6.7)**: Verify purchase monthly, purchase annual trial, cancel, expire, refund revocation, restore on fresh install, and Free→Plus→Free lapse (cellar stays readable).

---

## 3. App Review Notes Template

```text
Thank you for reviewing WineLM!

1. Testing Label Scanning Without a Physical Bottle:
   Open https://winelm-api.onrender.com/samples on a desktop screen and point the iPhone camera at any of the sample wine labels.

2. Third-Party AI Disclosure (Guideline 5.1.2(i)):
   On first launch, users confirm legal drinking age and explicitly consent to sending label photographs to Google's Gemini API (running on a paid Google Cloud Billing account; photos are not used for model training and are discarded after extraction). Users can review or revoke AI consent anytime under Me -> AI label reading.

3. Guest Mode, Sign In & Subscriptions (Guidelines 3.1.2, 4.8, 5.1.1(v)):
   - Guests can try 3 scans without creating an account.
   - Free accounts (Sign in with Apple or Email OTP) get 10 scans/month and 25 cellar bottles.
   - WineLM Plus subscriptions can be tested using the StoreKit Sandbox environment. Restore Purchases is available on the paywall and under Me -> Restore purchases.
   - Full in-app account deletion (including Sign in with Apple token revocation) is under Me -> Delete account.
```

---

## 4. Incident & Kill-Switch Runbook

- **Raise or lower plan limits without redeploy**:
  Set `PLANS_OVERRIDE_JSON` in Render, e.g.:
  ```json
  {"free": {"scans_per_month": 5}, "guest": {"scans_lifetime": 2}}
  ```
- **Spend spike / API abuse**:
  Lower `DAILY_SPEND_USD_CAP` (default `15.0`). At `80%` (`PAID_PRIORITY_THRESHOLD`), guest and free scans pause gracefully (`503`) while Plus users keep scanning; at `100%`, all new scans pause.
- **Enable model cascade (lower cost per scan)**:
  Set `GEMINI_MODEL_CASCADE=1` and `GEMINI_ESCALATE_BELOW_CONF=0.65`.
- **Support operations CLI**:
  - Grant/revoke Plus manually: `python scripts/grant_plan.py --user-id <uuid> --plan plus --days 30`
  - Reset a user's monthly quota: `python scripts/reset_quota.py --user-id <uuid>`
  - Check daily Gemini token & USD cost: `python scripts/usage_report.py --days 7`

---

## 5. Saved Supabase SQL Dashboard Queries (§12)

### Daily scans & estimated cost by plan
```sql
SELECT
  date_trunc('day', created_at) AS day,
  plan,
  COUNT(*) AS scans,
  ROUND(SUM(est_cost_usd)::numeric, 4) AS total_cost_usd,
  PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM scan_events
WHERE created_at >= NOW() - INTERVAL '30 days'
GROUP BY 1, 2
ORDER BY 1 DESC, 2;
```

### Active users by plan
```sql
SELECT
  COALESCE(e.plan, 'free') AS plan,
  COUNT(*) AS users
FROM profiles p
LEFT JOIN entitlements e ON e.user_id = p.id
GROUP BY 1
ORDER BY 2 DESC;
```

### Unidentified / fallback scan rate (quality monitor)
```sql
SELECT
  date_trunc('day', created_at) AS day,
  COUNT(*) AS total_scans,
  COUNT(*) FILTER (WHERE tier = 'unidentified') AS unidentified,
  ROUND(100.0 * COUNT(*) FILTER (WHERE tier = 'unidentified') / NULLIF(COUNT(*), 0), 1) AS unidentified_pct
FROM scan_events
WHERE created_at >= NOW() - INTERVAL '14 days'
GROUP BY 1
ORDER BY 1 DESC;
```

### Recent billing webhook events
```sql
SELECT
  received_at,
  event_type,
  app_user_id,
  processed
FROM billing_events
ORDER BY received_at DESC
LIMIT 50;
```
