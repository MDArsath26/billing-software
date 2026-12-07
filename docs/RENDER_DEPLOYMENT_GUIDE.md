# Render Production Deployment & One-Time Super Admin Bootstrap Guide

This guide documents the exact Render environment variables, build/start commands, and shell-free one-time Super Admin bootstrap steps for the Billing Software backend (PostgreSQL + MongoDB Atlas).

---

## 1. Required Render Web Service Environment Variables

Configure these in the **Render Dashboard → Web Service → Environment** (no `.env_prod` file is read when `RENDER` is set):

| Variable | Value / Format | Notes |
| :--- | :--- | :--- |
| `RENDER` | `true` | Automatically set by Render; bypasses local `.env_*` loading in `config/settings.py`. |
| `DEBUG` | `False` | Required for production; enforces a strong `SECRET_KEY`. |
| `SECRET_KEY` | `<50+ char random string>` | Generate locally: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DATABASE_URL` | `<Render PostgreSQL Internal Database URL>` | Provided by Render PostgreSQL (`dj_database_url` reads this for `auth_user` and `accounts_superadmin_bootstrap`). |
| `MONGO_ENV` | `atlas` | Switches MongoEngine to `MONGO_ATLAS_URI`. |
| `MONGO_ATLAS_URI` | `mongodb+srv://<user>:<password>@<cluster>/<db>?retryWrites=true&w=majority` | MongoDB Atlas connection string. |
| `ALLOWED_HOSTS` | `<your-backend>.onrender.com` | Comma-separated hostnames without protocol. |
| `CORS_ALLOWED_ORIGINS` | `https://<your-frontend-domain>` | Comma-separated frontend origins (e.g. Vercel / Render Static Site URL). |
| `CSRF_TRUSTED_ORIGINS` | `https://<your-frontend-domain>,https://<your-backend>.onrender.com` | Include `https://` scheme. |
| `TIME_ZONE` | `Asia/Kolkata` | Optional (defaults to `Asia/Kolkata`). |
| `JWT_ACCESS_MINUTES` | `60` | Optional access token lifetime. |
| `JWT_REFRESH_DAYS` | `1` | Optional refresh token lifetime (e.g. `1` or `7`). |
| `TRUSTED_PROXY_COUNT` | `1` | Reverse-proxy hop count for client IP rate limiting (`1` on Render/Cloudflare, or `2` behind both Cloudflare + Render). |
| `EMAIL_PROVIDER` | `resend` | Selects transactional email backend (`resend`, `smtp`, or `console` dev-only). Use `resend` on Render Free because outbound SMTP ports are blocked. |
| `RESEND_API_KEY` | `<re_...>` | Required when `EMAIL_PROVIDER=resend`; set only in Render Dashboard Environment (**never commit to Git**). |
| `DEFAULT_FROM_EMAIL` | `Kanakku <onboarding@resend.dev>` | Use `Kanakku <onboarding@resend.dev>` for initial Resend onboarding testing (sends only to your verified Resend account email) until a custom domain is verified in Resend. |
| `EMAIL_TIMEOUT` | `10` | HTTPS/SMTP request timeout in seconds so slow provider calls fail fast without stalling workers. |
| `EMAIL_BACKEND` | *(optional override)* | Optional explicit Django backend class (e.g. `accounts.services.email_backends.ResendEmailBackend`); resolved automatically when `EMAIL_PROVIDER=resend`. |

> **Enabling Public Self-Service Registration on Render (With Resend HTTPS API):**
> 1. Set `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL`, and `EMAIL_TIMEOUT=10` in **Render Dashboard → Environment** and redeploy.
> 2. Validate configuration without exposing secrets via `python manage.py verify_smtp`.
> 3. While using `onboarding@resend.dev` (no custom domain yet), Resend only delivers to your Resend account's verified email address. Verify a custom domain in Resend and update `DEFAULT_FROM_EMAIL` before opening public registration to external shop owners.
> 4. When ready, sign in to `/super-admin/settings`, confirm **Email OTP: Configured** is active, check **Allow Public Self-Serve Shop Registrations**, and save (`GET /api/auth/onboarding/config/` → `registration_enabled: true`, `channels.email_otp: true`).

### Temporary One-Time Bootstrap Environment Variables (Remove After Initial Bootstrap)

| Variable | Value / Format | Notes |
| :--- | :--- | :--- |
| `SUPERADMIN_BOOTSTRAP_SECRET` | `<32+ char random secret>` | Required for either bootstrap method. Generate via `python -c "import secrets; print(secrets.token_urlsafe(48))"`. **Delete from Render after bootstrap.** |
| `SUPERADMIN_USERNAME` | `<initial-admin-username>` | Required if using the Start Command method or an empty POST body. |
| `SUPERADMIN_EMAIL` | `<initial-admin-email>` | Valid email address for the initial Super Admin. |
| `SUPERADMIN_PASSWORD` | `<strong-password>` | Must pass Django `AUTH_PASSWORD_VALIDATORS`. **Delete from Render after bootstrap.** |

---

## 2. Render Build & Start Commands (No Paid Render Shell Required)

- **Root Directory:** `backend`
- **Build Command:**
  ```bash
  pip install -r requirements.txt && python manage.py collectstatic --noinput
  ```
- **Start Command (Automatic Env-Var Bootstrap Option):**
  ```bash
  python manage.py migrate && python manage.py bootstrap_superadmin && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
  ```
  - `migrate` creates `auth_user` and `accounts_superadmin_bootstrap` in Render PostgreSQL.
  - `bootstrap_superadmin` creates the single Super Admin once when `SUPERADMIN_BOOTSTRAP_SECRET` (`>= 32` chars) and `SUPERADMIN_USERNAME` / `SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD` are set, then marks `accounts_superadmin_bootstrap.completed = True` so all future restarts safely skip without creating duplicates.
- **Start Command (Protected HTTP Endpoint Option):**
  ```bash
  python manage.py migrate && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
  ```

---

## 3. Executing & Locking the One-Time Bootstrap

### Option A — Automatic via Start Command (Recommended)
1. Set `SUPERADMIN_BOOTSTRAP_SECRET`, `SUPERADMIN_USERNAME`, `SUPERADMIN_EMAIL`, and `SUPERADMIN_PASSWORD` in Render Dashboard alongside the core env vars above.
2. Deploy the web service. Render executes `migrate && bootstrap_superadmin && gunicorn ...`.
3. Confirm in Render Logs: `Initial Super Admin account created for username='...'` (no password or secret is logged).
4. **Immediately delete** `SUPERADMIN_BOOTSTRAP_SECRET`, `SUPERADMIN_USERNAME`, `SUPERADMIN_EMAIL`, and `SUPERADMIN_PASSWORD` from Render Environment Variables (this triggers a clean redeploy where `bootstrap_superadmin` logs `Super Admin bootstrap already completed; skipping.`).

### Option B — Protected One-Time HTTP POST (`POST /api/admin/auth/bootstrap/`)
1. Set `SUPERADMIN_BOOTSTRAP_SECRET` (`>= 32` chars) in Render Environment Variables and deploy.
2. Send **one** HTTPS `POST` request with the `X-Bootstrap-Secret` header:
   ```bash
   curl -X POST "https://<your-backend>.onrender.com/api/admin/auth/bootstrap/" \
     -H "Content-Type: application/json" \
     -H "X-Bootstrap-Secret: <YOUR_32_PLUS_CHAR_BOOTSTRAP_SECRET>" \
     -d '{
       "username": "<initial-admin-username>",
       "email": "<initial-admin-email>",
       "password": "<strong-password>"
     }'
   ```
   *(If `SUPERADMIN_USERNAME`, `SUPERADMIN_EMAIL`, and `SUPERADMIN_PASSWORD` are set as Render env vars, you may omit them from the JSON body.)*
3. Expected response (`201 Created`):
   ```json
   {
     "detail": "Initial Super Admin account created. Bootstrap is now permanently disabled.",
     "user": {
       "id": 1,
       "username": "<initial-admin-username>",
       "email": "<initial-admin-email>",
       "is_superuser": true,
       "is_staff": true,
       "is_platform_admin": true,
       "role": "SUPER_ADMIN"
     }
   }
   ```
4. Any subsequent call to `POST /api/admin/auth/bootstrap/` returns `403 Forbidden` (`"Super Admin bootstrap is disabled."`), even if the valid secret is supplied.
5. **Remove `SUPERADMIN_BOOTSTRAP_SECRET`** from Render Dashboard Environment Variables as defense-in-depth.

---

## 4. Verification After Deployment

1. Open your frontend Super Admin login page (`https://<your-frontend-domain>/super-admin/login`) and sign in with the bootstrapped username/email and password.
2. `POST /api/admin/auth/login/` issues JWTs containing `is_platform_admin: true` and `role: "SUPER_ADMIN"`.
3. Verify `GET /api/admin/auth/me/` and `GET /api/admin/system/health/` succeed from the Dashboard.
4. Confirm a repeat `POST /api/admin/auth/bootstrap/` returns `403 Forbidden`.
