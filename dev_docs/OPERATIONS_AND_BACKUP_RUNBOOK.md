# Kanakku SaaS — Operations, Backup & Incident Response Runbook (SM8)

**Version:** 1.0  
**Scope:** Shared Reliability, Health Probes, Backup & Restore, Secret Management, and Incident Response

---

## 1. Health & Readiness Endpoints

- **Liveness:** `GET /api/health/` — returns `200 OK` (`{"status": "ok"}`) if the Django/Gunicorn process is responsive. Exempt from `MaintenanceModeMiddleware` and `TenantScopingMiddleware`.
- **Readiness:** `GET /api/health/ready/` — verifies relational database (`SELECT 1`), MongoDB (`ping`), and shared cache (`set`/`get` probe). Returns `200 OK` (`"ready"`) or `503 Service Unavailable` (`"degraded"`).
- **Super Admin Diagnostics:** `GET /api/admin/system/health/` — requires `IsPlatformSuperAdmin`; reports DB latencies, disk utilization, Python/Django versions, and maintenance mode status.

---

## 2. Production Environment Variables

Never commit `.env`, `.env_local`, or `.env_prod` files to version control.

| Variable | Required in Prod | Purpose |
|---|---|---|
| `DEBUG` | `False` | Disables debug tracebacks and enforces strict `SECRET_KEY` + shared cache checks |
| `SECRET_KEY` | Yes (≥32 chars) | Django cryptographic signing & HMAC challenge hashing |
| `DATABASE_URL` | Yes | PostgreSQL connection string for auth/identity/challenges |
| `MONGO_ENV` / `MONGO_ATLAS_URI` | Yes | MongoDB Atlas URI for business documents (`billing_db`) |
| `REDIS_URL` | Recommended | Shared Redis cache for rate limits, OTP dispatch locks, Google nonces, and entitlements (falls back to PostgreSQL `DatabaseCache` `django_shared_cache` if unset) |
| `CORS_ALLOWED_ORIGINS` | Yes | Exact frontend origins allowed for API & Google GIS XHR calls |
| `CSRF_TRUSTED_ORIGINS` | Yes | Trusted origins for CSRF |
| `ALLOWED_HOSTS` | Yes | Comma-separated hostnames |
| `TRUSTED_PROXY_COUNT` | Yes | `1` behind Render/reverse proxy for accurate rate-limit IP extraction |
| `GOOGLE_OAUTH_CLIENT_ID` | Optional | Enables Google Sign-In/Sign-Up when set |
| `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Recommended | SMTP delivery for Email OTP and password recovery |
| `SMS_DELIVERY_PROVIDER` | Optional | Dotted adapter path implementing `.send_sms(phone_number, message)` |
| `TRIAL_DURATION_DAYS` | Optional (`14`) | Self-service Premium trial length |
| `ENFORCE_SUBSCRIPTION_LIMITS` | Optional (`False`) | Launch policy keeps core billing free (`False`); set `True` when subscription enforcement is enabled |

---

## 3. Backup & Restore Verification Procedure

### Creating a Full Snapshot
Run from `backend/`:
```bash
python scripts/backup_restore.py --output ./backups
```
This exports:
1. Relational auth & identity records (`auth.User`, `accounts.UserIdentity`, `accounts.SuperAdminBootstrapState`) to `django_auth_backup.json`.
2. All 17 MongoDB tenant & platform collections (`stores`, `store_profiles`, `store_memberships`, `subscription_plans`, `platform_config`, `categories`, `subcategories`, `products`, `product_variants`, `customers`, `invoices`, `invoice_sequences`, `invoice_returns`, `stock_movements`, `store_notifications`, `support_requests`, `platform_audit_logs`) to `mongo/*.json`.
3. `manifest.json` with expected document counts and verifies integrity immediately.

### Verifying an Existing Backup
```bash
python scripts/backup_restore.py --verify ./backups/kanakku-backup-<timestamp>
```

### Scheduled Housekeeping Commands
- `python manage.py cleanup_expired_auth_challenges --days 7` — purge expired/consumed OTP & reset tokens.
- `python manage.py process_trial_expiries` — send trial expiry warnings (≤3 days) and transition expired `TRIAL` shops cleanly to `EXPIRED` / Free experience without charging.

---

## 4. Data Retention & Incident Response

- **Retention Policy (`BUSINESS_POLICIES.md`):**
  - Suspended / cancelled accounts retain all business & invoice records.
  - Account deletion enters `PENDING_DELETION` with a **30-day recovery window** before permanent deletion (targeted within **90 days**, subject to legal/tax retention).
- **Emergency Maintenance Mode:**
  - Super Admin can toggle Maintenance Mode in `/super-admin/settings` (`PUT /api/admin/settings/platform/`), immediately returning `503 Service Unavailable` to store APIs while preserving `/api/admin/*` and `/api/health/*` access.
- **Incident Correlation:**
  - Every HTTP request carries `X-Request-ID` (`RequestCorrelationMiddleware`), propagated into `PlatformAuditLog.correlation_id` for cross-service tracing.
