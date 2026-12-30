# MailGenius AI — Real Gmail OTP Email Verification Setup (Resend)

**Service:** [Resend](https://resend.com) (Official Python SDK: `resend`)  
**Applies to:** Registration Email OTP Verification, Resend OTP, Password Reset, and Email Change Confirmation  
**Last Updated:** 2026-12-06

---

## 1. Overview

MailGenius AI delivers real transactional OTP emails to Gmail and any other inbox using the **official Resend Python SDK** (`resend.Emails.send`).

- **No simulated delivery:** When `EMAIL_PROVIDER=resend` (or when `RESEND_API_KEY` is configured), the backend calls Resend's API directly, verifies that Resend returns an accepted message `id`, and stores only the operational receipt (`delivery_provider`, `provider_message_id`) alongside the salted HMAC-SHA256 hash of the 6-digit OTP.
- **Fail-closed security:** If `RESEND_API_KEY` or `RESEND_FROM_EMAIL` is missing, or if Resend rejects the request, registration rolls back cleanly inside a database transaction and returns HTTP `503` (or `400` for invalid recipient) without leaking secrets or creating a dangling unverified user.
- **Zero OTP exposure:** Plaintext OTP codes and API keys are never persisted to PostgreSQL, never returned in API responses, and never written to application logs.

---

## 2. Step-by-Step Resend Configuration

### Step 1 — Create a Resend Account
1. Sign up or log in at [https://resend.com](https://resend.com).
2. Open the Resend dashboard.

### Step 2 — Create a Resend API Key
1. Go to **API Keys** → **Create API Key**.
2. Name it (e.g., `mailgenius-ai-dev` or `mailgenius-ai-prod`).
3. Grant **Sending access** (least privilege — full access is not needed).
4. Copy the generated key (starts with `re_`). Store it securely; Resend shows it only once.

### Step 3 — Verify a Sending Domain (Required to Send to Real Gmail Addresses)
> **Important Resend Restriction (`onboarding@resend.dev`):**  
> Resend's default sandbox address `onboarding@resend.dev` can **only** send test emails to the single email address that owns your Resend account. To deliver OTP emails to arbitrary real Gmail addresses (e.g., `example@gmail.com` or your users' inboxes), you **must** verify a domain you control.

1. In the Resend dashboard, go to **Domains** → **Add Domain**.
2. Enter your sending domain or subdomain (recommended: a dedicated transactional subdomain like `mail.yourdomain.com`).
3. Select your preferred region (e.g., `us-east-1` or `eu-west-1`).
4. Add the DNS records Resend displays at your DNS provider (Cloudflare, Route 53, Namecheap, GoDaddy, etc.):
   - **SPF** (`TXT` record authorizing Resend / Amazon SES send path)
   - **DKIM** (`TXT` / `CNAME` cryptographic signing records)
   - **MX** (for bounce/return-path handling on the subdomain)
   - **DMARC** (`TXT` record on `_dmarc.yourdomain.com`, e.g., `v=DMARC1; p=none;` initially, tightening to `quarantine`/`reject` once verified)
5. Click **Verify DNS Records** in Resend and wait until the domain status changes to **Verified** (usually 1–10 minutes depending on DNS TTL).

### Step 4 — Install Backend Dependencies & Apply Migrations
From the `backend/` directory inside your Python virtual environment:

```bash
pip install -r requirements/base.txt
# Or explicitly install the official SDK:
pip install resend

python manage.py migrate
```

Migration `accounts.0011_resend_otp_tracking_and_purpose` adds `purpose`, `delivery_provider`, and `provider_message_id` fields for verified OTP scope isolation and Resend delivery receipt tracking.

### Step 5 — Configure Backend Environment Variables
Edit `backend/.env` (never commit `.env` to Git):

```env
EMAIL_PROVIDER=resend
RESEND_API_KEY=re_your_actual_api_key
RESEND_FROM_EMAIL=MailGenius AI <verify@yourdomain.com>
RESEND_TIMEOUT_SECONDS=10

OTP_EXPIRY_MINUTES=5
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5

# Local/staging repeat-registration testing exception ONLY (strictly False in production)
OTP_TEST_MODE=True
OTP_TEST_EMAIL=dummy280805@gmail.com
OTP_TEST_RESEND_COOLDOWN_SECONDS=5
```

> **Production Safety:** In `config.settings.production`, Django sets `IS_PRODUCTION_ENV=True`, enforces `OTP_TEST_MODE=False` (failing fast with `ImproperlyConfigured` if `OTP_TEST_MODE=True`), and refuses to boot if `EMAIL_PROVIDER=resend` is missing either `RESEND_API_KEY` or `RESEND_FROM_EMAIL`.

### Step 6 — Start Backend & Frontend
```bash
# Terminal 1 (Backend on port 8000)
python backend/manage.py runserver 0.0.0.0:8000

# Terminal 2 (Frontend on port 3000)
npm run dev
```

---

## 3. How to Test Real Gmail OTP Delivery & Repeat Registration (`dummy280805@gmail.com`)

When `OTP_TEST_MODE=True` and `OTP_TEST_EMAIL=dummy280805@gmail.com` are set in a non-production environment:

- Every valid registration submission with `dummy280805@gmail.com` generates a fresh 6-digit OTP, invalidates the previous unused registration OTP, and dispatches a real email via Resend.
- No duplicate `User` rows are ever created — the existing test user record is reused safely without downgrading `is_email_verified` or overwriting its password/profile fields.
- Standard duplicate-registration protection (`409 EMAIL_ALREADY_REGISTERED`), cooldown (`60s`), max attempts (`5`), and strict rate limits remain enforced for **all other email addresses**.
- Even for the test recipient, bounded flood-protection throttles (`THROTTLE_AUTH_REGISTER_TEST=30/min`, `THROTTLE_AUTH_OTP_RESEND_TEST=30/min`) and full OTP expiry/attempt/single-use checks remain active.

### Walkthrough
1. Open `http://localhost:3000/register`.
2. Register with `dummy280805@gmail.com`, a full name, and a strong password (10+ characters with uppercase, lowercase, number, and symbol).
3. Confirm you land on `/verify-email` displaying the masked email (`du***05@gmail.com`).
4. Open the Gmail inbox for `dummy280805@gmail.com` and find **`Verify Your Email – MailGenius AI`**.
5. Enter or paste the 6-digit OTP and click **Verify email & continue** → confirms account activation and JWT login.
6. Sign out from the workspace menu (or click **Register again or use another email** on `/verify-email`), return to `/register`, and submit `dummy280805@gmail.com` again.
7. Confirm a **second fresh OTP email** arrives in `dummy280805@gmail.com` via Resend, the older OTP is rejected if attempted, and the newest OTP verifies cleanly without creating duplicate users.
8. (Optional) Verify the Resend delivery receipts in **Resend Dashboard → Emails** (matching `provider_message_id` stored on `EmailVerificationOTP` in Django Admin).

---

## 4. Security & Rate-Limiting Guarantees

| Protection | Enforcement |
|---|---|
| **Cryptographic OTP generation** | `secrets.randbelow(1_000_000)` zero-padded to 6 digits |
| **Hashed storage only** | Per-record 128-bit salt + `HMAC-SHA256(SECRET_KEY, "{purpose}:{salt}:{otp}")`; verified via `hmac.compare_digest` |
| **Purpose isolation** | OTP records are scoped to `purpose="email_verification_otp"` in both DB constraints and HMAC domain separation |
| **Expiry** | `OTP_EXPIRY_MINUTES=5` (configurable) |
| **Attempt limit** | `OTP_MAX_ATTEMPTS=5`; exceeding locks & invalidates the active OTP (`HTTP 429 OTP_ATTEMPTS_EXCEEDED`) |
| **Single-use & atomic locking** | `transaction.atomic()` + `select_for_update()` on `User` and `EmailVerificationOTP` prevents concurrent double-verification |
| **Resend cooldown & invalidation** | `OTP_RESEND_COOLDOWN_SECONDS=60` enforced atomically; issuing a new OTP invalidates all prior active OTPs |
| **Rate limiting** | Dual per-IP (`auth_otp_verify`, `auth_otp_resend`) and per-email (`auth_otp_verify_email`, `auth_otp_resend_email`) DRF throttles |

---

## 5. Troubleshooting Common Resend / OTP Issues

| Symptom / Error Code | Cause | Resolution |
|---|---|---|
| `503 EMAIL_PROVIDER_NOT_CONFIGURED` | `RESEND_API_KEY` or `RESEND_FROM_EMAIL` missing, or `resend` package not installed | Install `pip install resend`, set `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, and `RESEND_FROM_EMAIL` in `backend/.env`, and restart Django |
| `503 EMAIL_SENDER_DOMAIN_INVALID` | Using `onboarding@resend.dev` to send to another Gmail address, or sender domain not yet verified | Verify your custom domain in Resend DNS settings and set `RESEND_FROM_EMAIL=MailGenius AI <verify@your-verified-domain.com>` |
| `503 EMAIL_PROVIDER_AUTH_ERROR` | Invalid or revoked Resend API key | Generate a fresh Sending-access API key in Resend and update `RESEND_API_KEY` |
| `503 EMAIL_PROVIDER_RATE_LIMITED` | Resend account rate limit exceeded | Wait briefly or upgrade Resend sending tier |
| `503 EMAIL_DELIVERY_TIMEOUT` | Network/firewall blocking outbound HTTPS to `api.resend.com` | Check outbound HTTPS access on port 443 and adjust `RESEND_TIMEOUT_SECONDS` if needed |
| `400 OTP_EXPIRED` | More than `OTP_EXPIRY_MINUTES` elapsed | Click **Resend code** on `/verify-email` to issue a fresh 6-digit OTP |
| `429 OTP_COOLDOWN` | Requested another OTP before cooldown finished | Wait for the live countdown timer (`60s` default) to complete |
| Email lands in Gmail Spam | Missing SPF, DKIM, or DMARC DNS records | Complete all Resend domain DNS records and verify alignment in Resend Dashboard |
