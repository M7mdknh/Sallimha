# Staging on Vercel, Neon and Cloudflare: step by step

Decision record: [ADR-0017](../adr/0017-vercel-neon-cloudflare-staging.md). Every variable is explained in
[.env.example](../../.env.example).

**Who does what.** You (the owner) create the accounts, generate the keys and paste them straight into the Vercel and
Cloudflare dashboards. Never paste a key into a chat, an issue, a commit or a screenshot. Claude prepares the code,
reads the results with you and checks the deployment, and creates no accounts.

**Cost.** Everything below uses free plans:
- Vercel Hobby is for personal, non-commercial use (Vercel terms §4). That fits staging with synthetic data. A paying
  venue needs Vercel Pro ($20 per user per month) or the Oracle plan.
- Neon's free plan: check its compute allowance (step 2).
- Cloudflare R2's free allowance covers the photos of a pilot.

Status of each item: **to be confirmed on the first deploy** until observed. Real WhatsApp checks stay **BLOCKED**
until seen on real phones.

## 0. Before you start
- Merge the open pull requests into `main` first. Vercel deploys `main`.
- Choose the staging address, for example `staging.<your-domain>`. Without a domain, Vercel's own
  `<project>.vercel.app` address works; use it wherever this guide says *staging address*.

## 1. Vercel project
1. vercel.com → sign up with GitHub → **Add New → Project** → import `M7mdknh/Sallimha`.
2. **Root Directory: `services/api`.** Leave "Include files outside the root directory in the Build Step" switched on:
   the build needs `apps/web`. The framework should be detected as Django. Build and install commands come from
   `services/api/pyproject.toml` (`[tool.vercel]`), so leave them empty.
3. **Do not deploy yet.** If Vercel deploys automatically, let it fail: the variables are missing. That is expected
   and harmless.

## 2. Database: Neon PostgreSQL (free)
1. Vercel project → **Storage → Create Database → Neon** → free plan → region **Frankfurt (eu-central-1)**. Connect it
   to the project for **Production** (and Preview if you want preview deployments to work).
2. Vercel adds the connection variables. Open **Settings → Environment Variables** and check:
   - `DATABASE_URL`: the **pooled** URL (its host contains `-pooler`). If Neon named it differently, create
     `DATABASE_URL` with that pooled value.
   - `DATABASE_URL_UNPOOLED`: the **direct** URL (host without `-pooler`), used only by the build for migrations.
     Create it if Neon named it differently.
3. Add `DATABASE_POOLED` = `1`.
4. On Neon's free plan, check the monthly compute allowance. The per-minute tick (step 6) keeps the database awake;
   step 6 shows how to limit it to event hours.

## 3. Photos: Cloudflare R2 (free)
1. dash.cloudflare.com → **R2** → enable R2 (the free plan may ask for a card on file: decide before entering one).
2. **Create bucket**: `sallimhum-staging-photos`, location hint *Eastern Europe* or automatic. Public access stays
   **off**.
3. R2 → **Manage API tokens → Create API token**. Permission **Object Read & Write**, **only this bucket**, no expiry
   or the date you prefer.
4. Cloudflare shows the **Access Key ID**, **Secret Access Key** and the S3 **endpoint**
   (`https://<account-id>.r2.cloudflarestorage.com`) **once**. Paste them into Vercel straight away (step 4). The
   endpoint is your account ID in place of `<account-id>`, **without the `<` and `>`**, for example
   `https://0123abcd…r2.cloudflarestorage.com`. With the brackets left in, every photo upload fails (seen
   2026-12-12); `/readyz` then shows `"photos": "misconfigured"`.

## 4. All variables in Vercel
Vercel → project → **Settings → Environment Variables**. Environment: **Production**. Tick **Sensitive** for every
secret.

Generate secrets on your own computer, one per line, and paste each output into the dashboard:
- **`DJANGO_SECRET_KEY`, `HASH_KEY`, `WORKER_TICK_SECRET`:** run
  `python3 -c "import secrets; print(secrets.token_urlsafe(64))"` once for each.
- **`FIELD_ENCRYPTION_KEY`:** run
  `python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. If it is lost, every
  stored phone number becomes unreadable.

**Save every generated secret in your password manager as well.** Vercel does not show Sensitive values again, and
step 5 needs them once on your computer.

**App and security**

| Variable | Value |
|---|---|
| `SALLIMHA_ENV` | `staging` |
| `DJANGO_SECRET_KEY` | generated |
| `HASH_KEY` | generated |
| `FIELD_ENCRYPTION_KEY` | generated (keep a copy) |
| `DJANGO_ALLOWED_HOSTS` | the staging host name, e.g. `staging.example.com` (no `https://`) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://` + the staging host name |
| `TRUSTED_PROXY_COUNT` | `1` (Vercel's edge; to be confirmed on the first deploy) |

**Database** (step 2)

| Variable | Value |
|---|---|
| `DATABASE_URL` | pooled URL |
| `DATABASE_URL_UNPOOLED` | direct URL |
| `DATABASE_POOLED` | `1` |

**Worker**

| Variable | Value |
|---|---|
| `WORKER_MODE` | `request` |
| `WORKER_TICK_SECRET` | generated (the same value goes to Cloudflare in step 6) |
| `WORKER_HEARTBEAT_STALE_SECONDS` | `150` |

**Photos** (step 3)

| Variable | Value |
|---|---|
| `MEDIA_STORAGE` | `s3` |
| `MEDIA_S3_BUCKET` | `sallimhum-staging-photos` |
| `MEDIA_S3_REGION` | `auto` |
| `MEDIA_S3_ENDPOINT_URL` | the R2 endpoint, `https://` + account ID + `.r2.cloudflarestorage.com`, no `<` `>` |
| `MEDIA_S3_SSE` | `none` (R2 does not document the AES256 header; R2 at-rest encryption to be confirmed) |
| `MEDIA_S3_ACCESS_KEY_ID`, `MEDIA_S3_SECRET_ACCESS_KEY` | the R2 token. Not the `AWS_*` names: Neon's integration already uses `AWS_ACCESS_KEY_ID` |

**WhatsApp.** The app does not start without these two, so do section 7, steps 1, 2 and 4, before the first deploy:

| Variable | Value |
|---|---|
| `WHATSAPP_TRANSPORT` | `cloud` |
| `WHATSAPP_APP_SECRET` | Meta App Dashboard → App settings → Basic → App secret (section 7, step 4) |

The other WhatsApp variables can wait. Until they are set, staging reports WhatsApp **not configured**.

**Optional:** `GOOGLE_MAPS_BROWSER_KEY` (docs/staging/google-maps.md).

**Never set:**
- `DJANGO_DEBUG`
- `SIMULATOR_ENABLED`
- `VITE_SALLIMHA_DEV_TOOLS`

The app refuses to start with them outside local development.

## 5. First deploy
1. Vercel → **Deployments → Redeploy** (or push to `main`). The build log shows `vercel-build: building the staff
   app`, then `applying migrations (production deployment)`.
2. If the build stops at migrations:
   - check `DATABASE_URL_UNPOOLED`;
   - if the log says `python: not found`, tell Claude; the build command then needs `uv run`.
3. **Custom domain** (optional): Vercel → **Settings → Domains → Add** your staging host name. Vercel shows the DNS
   record. Add it in Cloudflare → your domain → **DNS**, with the proxy **off (grey cloud, DNS only)**, so Vercel issues
   the certificate and sees the real client address.
4. Check in a browser:
   - `https://<staging address>/healthz` shows `"status": "ok"` and the deployed commit as `release`;
   - `/readyz` shows `"worker": "missing"` until step 6 runs.
5. **First organisation and admin**: `bootstrap_site`, then `changepassword <mobile>` (docs/PRODUCTION_SETUP.md §8,
   item 6).
   They run once on your computer against the staging database, with the same variables as Vercel.
   - Paste the variables from your password manager into that terminal only, never into a file or a chat.
   - Claude walks you through it at this point.

## 6. Worker tick: Cloudflare Cron Trigger (free)
Without this, offer deadlines and alerts never run.
1. Cloudflare → **Workers & Pages → Create → Worker**. Name it `sallimhum-worker-tick`. Replace the code with
   [`infra/cloudflare/worker-tick/src/index.js`](../../infra/cloudflare/worker-tick/src/index.js) and **Deploy**.
   With Wrangler instead: `npx wrangler deploy` from `infra/cloudflare/worker-tick`.
2. Worker → **Settings → Variables and Secrets**:
   - `TICK_URL` (text) = `https://<staging address>/internal/worker-tick`;
   - `WORKER_TICK_SECRET` (**secret**) = the same value as in Vercel.
3. Worker → **Settings → Triggers → Cron Triggers → Add**: `* * * * *` (every minute).
   - To save database hours, use event hours only, in UTC. For example `* 13-23 * * *` is 16:00–02:59 Riyadh time.
   - Outside those hours, deadlines and alerts wait for the next tick. Customer taps and staff actions still run
     immediately.
4. After a minute:
   - `/readyz` shows `"worker": "ok"`. In this setup it judges the per-minute tick only, so it turns `stale` if the
     cron stops, even while staff keep working;
   - the Worker's **Logs** show successful runs. A run marked failed means the address or the secret is wrong.

## 7. WhatsApp
The full checklist with acceptance checks is [whatsapp-onboarding.md](whatsapp-onboarding.md) (section A). In short:
1. **business.facebook.com**: create a Meta **Business portfolio** for Sallimhum. Turn on two-factor authentication.
2. **developers.facebook.com → My Apps → Create app**: use case *Connect with customers through WhatsApp*, linked to
   that portfolio. Meta creates a WhatsApp Business Account and a **test number**.
3. **WhatsApp → API Setup**:
   - **Phone number ID** → Vercel `WHATSAPP_PHONE_NUMBER_ID`;
   - add the test phones that may receive messages (the test number only messages that list).
4. **App settings → Basic → App secret** (Show) → Vercel `WHATSAPP_APP_SECRET`.
5. **Verify token**: generate one like the secrets above → Vercel `WHATSAPP_VERIFY_TOKEN`. Keep it for step 7.
   Also add `WHATSAPP_DISPLAY_NUMBER` (Config) = the number customers write to, e.g. `+966551989418`. Settings →
   WhatsApp then shows the ready-message link and its QR code (ADR-0020).
6. **Permanent token**:
   1. business.facebook.com → **Settings → Users → System users → Add** (role Admin).
   2. **Assign assets**: the app and the WhatsApp account, full control.
   3. **Generate token**: choose the app and tick `whatsapp_business_messaging` and `whatsapp_business_management` →
      Vercel `WHATSAPP_ACCESS_TOKEN`.

   The temporary token on API Setup expires within a day; do not use it.
7. **Redeploy** in Vercel, so the app reads the new variables. Then go to **WhatsApp → Configuration → Webhook →
   Edit**:
   - Callback URL `https://<staging address>/webhooks/whatsapp`;
   - Verify token from step 5;
   - **Verify and save**;
   - then **Manage → subscribe to `messages`**.
8. **Templates**: Claude drafts the Arabic and English texts (whatsapp-onboarding.md section C). You submit them in
   WhatsApp Manager → **Message templates**, category **Utility**.
   - `guest_parked_photo` has an **image header**. Meta's acceptance of that header is unconfirmed until approved.
   - Templates are only needed outside the 24-hour customer window. Messages to a customer who wrote in the last 24
     hours work without them.
9. Run the real journey together (whatsapp-onboarding.md A9). Record PASS only for what was observed on real phones.

## 8. What is still unconfirmed after this guide
Each is marked PASS only when observed on staging:
- the Vercel build (Node and Python in one build, `python` on the build path);
- the console served from the function (served correctly when run locally from `services/api/console_dist`);
- car photo uploads against Vercel's request-size limit (the app shrinks photos to 1600 px JPEG before upload);
- `TRUSTED_PROXY_COUNT=1` behind Vercel;
- R2 without the encryption header;
- the Neon variable names;
- the Neon free compute allowance against the tick;
- the image-header template;
- every real WhatsApp check.
