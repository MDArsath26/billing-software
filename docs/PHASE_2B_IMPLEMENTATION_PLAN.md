# Phase 2B Implementation Plan: Email/Phone OTP Verification & Google OAuth

**Project:** Kanakku Billing SaaS  
**Branch:** `arshad`  

### Phase Boundaries & Scope
- **Phase 2A (Completed):** Identity foundation (`UserIdentity`, `AuthChallengeToken`), email/phone/username login, password recovery, shared rate-limiting cache, and security hardening (`0001`–`0004` migrations).
- **Phase 2B (This Plan):** Backend self-service registration APIs, Email & Phone 6-digit OTP verification, isolated authenticated secondary contact verification, Google OAuth authentication (with nonce/replay/CSRF/OIDC-compliant `aud` & `azp` protection) & explicit authenticated linking, post-commit dispatch locking & PostgreSQL concurrency safeguards, and **only minimal frontend integration required for authentication** (`api.js` client helpers, `AuthContext` helpers, and minimal Google sign-in trigger on `Login.jsx`).
- **Phase 2C (Out of Scope):** Shop setup wizard, automated `Store` / tenant provisioning, `StoreMembership` / `StoreProfile` creation, 14-day Premium trial activation, scheduled Free-plan expiry downgrade, and Super Admin newly-registered shop visibility workflows.
- **Phase 2D (Out of Scope):** Full `/register` page UI, Email/Phone signup tabs, multi-step signup UX, dedicated 6-digit OTP verification screen, OTP countdown & resend UI, and full onboarding UX.

---

## 1. Existing Architecture Assessment

### Backend Identity, Auth & Middleware
- **Hybrid Data Architecture:**
  - **Relational DB (SQLite in local dev, PostgreSQL in production):** `django.contrib.auth.models.User`, `accounts.models.UserIdentity` (`accounts_user_identity`), `accounts.models.AuthChallengeToken` (`accounts_auth_challenge`), and `django_shared_cache`. Existing migrations in `backend/accounts/migrations/` are `0001_initial.py`, `0002_authchallengetoken_useridentity.py`, `0003_backfill_user_identities.py`, and `0004_create_shared_cache_table.py`.
  - **MongoDB (MongoEngine):** `StoreMembership`, `StoreProfile`, `UserProfile`, `PlatformConfig` (`allow_new_registrations = BooleanField(default=False)`), and `PlatformAuditLog`.
- **Middleware (`config.middleware.TenantScopingMiddleware`):**
  - Enforces store resolution for authenticated API routes outside `EXEMPT_PREFIXES`.
  - Currently exempts `/api/admin/`, `/admin/`, `/api/auth/login/`, `/api/auth/refresh/`, `/api/auth/me/`, `/api/auth/forgot-password/`, `/api/auth/reset-password/`, and `/api/auth/change-password/`.
  - **Required Phase 2B Update:** Add `/api/auth/register/`, `/api/auth/verify/`, `/api/auth/google/`, `/api/auth/identity/`, and `/api/auth/onboarding/config/` to `EXEMPT_PREFIXES`. Prefix matching automatically exempts sub-routes (`/api/auth/verify/resend/`, `/api/auth/google/challenge/`, `/api/auth/google/link/`, `/api/auth/google/unlink/`, `/api/auth/identity/verify/request/`, `/api/auth/identity/verify/confirm/`).
- **Caching & Rate Limiting (`config/settings.py` + `accounts/services/challenges.py`):**
  - Production (`DEBUG=False`) enforces shared cache across Gunicorn workers via `REDIS_URL` (`RedisCache`) or PostgreSQL `DatabaseCache` (`django_shared_cache`). Local dev (`DEBUG=True`) uses `LocMemCache`.
  - `enforce_rate_limit(scope, key, limit, window_seconds=900)` uses atomic `cache.add` + `cache.incr`, raising `RateLimitExceededError` (HTTP `429`) or failing closed with `RateLimitBackendUnavailableError` (HTTP `503`).
- **Authentication & Verification Gate (`accounts/services/identity.py` + `accounts/serializers.py`):**
  - `resolve_login_user` authenticates password via `authenticate(...)` before checking `email_verified` / `phone_verified`, preserving login compatibility for existing `username` accounts while blocking unverified email/phone logins.
  - `CustomTokenObtainPairSerializer.validate()` returns `{refresh, access, user: {id, username, email, email_verified, phone, phone_verified, active_store_id, role, stores, has_store, requires_shop_setup}}`.
- **Dependencies:**
  - Backend `requirements.txt` includes `requests>=2.31.0` and `djangorestframework-simplejwt`; Phase 2B adds `google-auth>=2.29.0`.
  - Frontend `package.json` includes `axios`, `react-router-dom`, and `lucide-react`.

### Frontend Auth Baseline
- `frontend/src/services/api.js` lists `"/register"` in `PUBLIC_PATHS`, and `landingConfig.js` exposes `VITE_PUBLIC_REGISTER_ROUTE` / `VITE_PUBLIC_TRIAL_ROUTE`.
- `AuthContext.jsx` manages `access_token`, `refresh_token`, `user`, `login()`, and `me()`. In Phase 2B, frontend changes remain limited to API client methods, `AuthContext` auth state helpers, and minimal Google sign-in wiring on `Login.jsx` — leaving full `/register`, OTP screens, and onboarding UX to Phase 2D.

---

## 2. Current Phase 2A Components to Reuse

| Component | Location | Reuse Role in Phase 2B |
|---|---|---|
| `UserIdentity` | `accounts/models.py` | Stores unique normalized `email`, `email_verified`, unique `phone`, `phone_verified`, unique `google_sub`, and `initial_trial_consumed`. Auto-normalizes on `clean()`/`save()`. |
| `AuthChallengeToken` | `accounts/models.py` | Provides `CHALLENGE_PURPOSE_CHOICES` (`"VERIFY_CONTACT"`, `"PASSWORD_RESET"`), `channel` (`"EMAIL"`, `"PHONE"`), `target`, `token_hash`, `expires_at`, `attempts`, `max_attempts`, `consumed_at`, and composite index `acct_chg_lookup_idx`. |
| `normalize_email`, `normalize_phone`, `looks_like_phone` | `accounts/validators.py` | Lowercases/trims email and normalizes E.164 phones (`+91` default for `[6-9]\d{9}` and `0[6-9]\d{9}`, enforcing `^\+[1-9]\d{7,14}$`). |
| `get_or_create_user_identity`, `resolve_store_memberships`, `resolve_login_user` | `accounts/services/identity.py` | Shared identity initialization, store lookup, username/email/phone login resolution, and JWT session payload builder. |
| `hash_challenge_secret`, `get_request_ip`, `enforce_rate_limit`, `create_auth_challenge` | `accounts/services/challenges.py` | HMAC-SHA256 challenge secret hashing (`"auth_challenge:"`), trusted-proxy IP extraction, shared atomic rate limits, and prior-challenge invalidation. Update `create_auth_challenge` so `VERIFY_CONTACT` issues a 6-digit CSPRNG OTP (`secrets.randbelow(1_000_000):06d`) for both `EMAIL` and `PHONE`, preserving 32-byte URL-safe tokens for `EMAIL` + `PASSWORD_RESET`. |
| `DeliveryResult`, `is_email_delivery_configured`, `send_email_challenge`, `is_sms_delivery_configured`, `send_sms_challenge`, `is_channel_delivery_configured` | `accounts/services/notifications.py` | Vendor-independent delivery layer (SMTP email + `settings.SMS_DELIVERY_PROVIDER` hook `.send_sms(phone_number=..., message=...)`). Add parallel `dispatch_verification_challenge(...)` and target masking helper. |
| `AUTH_PASSWORD_VALIDATORS` | `config/settings.py` | Validates password strength on public signup (`validate_password(password, user=...)`). |
| `PlatformConfig.allow_new_registrations` | `tenants/models.py` | Registration gate checked only on brand-new user creation (Email, Phone, or brand-new Google account). |

---

## 3. Initial Registration, Temporary Dispatch Lock & Commit-First Delivery

### Commit-First Registration & OTP Dispatch Sequence (Mandatory Order)
All initial signup flows (Email and Phone) follow this exact commit-first sequence — **no alternative pre-commit dispatch paths**:

1. **Validate inputs, rate limits, cooldowns, and delivery configuration:**
   - Enforce DB-agnostic per-IP (`10 / 15 min`) and per-normalized-target (`5 / 15 min`) rate limits first.
   - Check `is_email_delivery_configured()` (or `is_sms_delivery_configured()` for Phone) upfront; fail closed with `503 DELIVERY_UNAVAILABLE` if unconfigured.
   - Check 60-second per-target resend cooldown (`auth_cd:verify:<channel>:<target_hash>`) and fast-path temporary dispatch lock (`cache.get(lock_key)`); reject with `429 RESEND_COOLDOWN_ACTIVE` / `429 OTP_DISPATCH_IN_PROGRESS` (plus `Retry-After`) before creating a redundant challenge if either is already active. (Fail closed `503 CACHE_UNAVAILABLE` if cache is unreachable.)
   - Normalize contact (`normalize_email` / `normalize_phone`) and validate password with Django `AUTH_PASSWORD_VALIDATORS`.
2. **Create/update the user and create the OTP challenge inside a database transaction (`transaction.atomic()`):**
   - Lock matching `UserIdentity` rows with `select_for_update()` (and inspect legacy `User.objects.filter(email__iexact=norm_email)`).
   - **Staff / Superuser Isolation:** If matched user has `is_staff=True` or `is_superuser=True`, return uniform `409 ACCOUNT_ALREADY_EXISTS` without disclosing admin status.
   - **Verified / Active Account Conflict:** If an existing identity has `email_verified=True`, `phone_verified=True`, `google_sub is not None`, or >= 1 `StoreMembership`, reject with `409 ACCOUNT_ALREADY_EXISTS` using a generic neutral message (`"Unable to complete registration with this contact. If you already have an account, please sign in or reset your password."`).
   - **Abandoned Unverified Shell Reclaim:** If an existing unverified shell (`email_verified=False`, `phone_verified=False`, `google_sub is None`, `is_staff=False`, `is_superuser=False`, zero stores) owns that normalized target, update `set_password(password)`, update `first_name`/`last_name`, invalidate prior active `VERIFY_CONTACT` challenges, and proceed.
   - **Brand-New User Check:** Require `is_public_registration_enabled()` (`PlatformConfig.allow_new_registrations == True`); otherwise reject `403 REGISTRATION_DISABLED`. Generate a collision-safe internal username (`generate_unique_username()`), create `User` + `UserIdentity(email_verified=False, phone_verified=False)` inside savepoint `IntegrityError` handling (Section 4.3 & Section 13).
   - Create `AuthChallengeToken(user=user, channel="EMAIL", purpose="VERIFY_CONTACT", target=norm_email, ttl_minutes=10, max_attempts=5)` storing only `hash_challenge_secret(otp)`.
3. **Commit the transaction successfully:**
   - Complete and commit the entire `transaction.atomic()` block before touching any external email or SMS transport. If the database transaction rolls back (e.g., serialization error, DB disconnect, unrecoverable constraint collision), external OTP dispatch **never executes**.
4. **Acquire temporary shared-cache dispatch lock, then dispatch OTP ONLY after commit succeeds:**
   - **Distinction — Dispatch Lock vs. Resend Cooldown:**
     - **Temporary Dispatch Lock (`auth_dispatch_lock:<channel>:<target_hash>`, `OTP_DISPATCH_LOCK_TTL_SECONDS = 30`s):** Short-lived concurrency mutual-exclusion guard protecting external SMTP/SMS calls against simultaneous duplicate requests while an external send is in flight; always released in `finally` as soon as dispatch completes or fails.
     - **Resend Cooldown (`auth_cd:verify:<channel>:<target_hash>`, `OTP_RESEND_COOLDOWN_SECONDS = 60`s):** User/rate-throttling window applied **only after a successful dispatch**.
   - Generate a unique lock ownership token `lock_owner = secrets.token_hex(16)` and execute atomic `cache.add(lock_key, lock_owner, timeout=OTP_DISPATCH_LOCK_TTL_SECONDS)` scoped to `(channel, normalized_target)`.
   - If the shared cache is unavailable, fail closed (`503 CACHE_UNAVAILABLE`) without dispatching externally (invalidating the un-dispatched challenge).
   - If `cache.add()` returns `False` (another worker concurrently holds the lock), invalidate this caller's un-dispatched challenge (`consumed_at=timezone.now()`), never dispatch a duplicate OTP, and return a safe retry response (`429 OTP_DISPATCH_IN_PROGRESS` on `/register/` and `/identity/verify/request/`; uniform `202` on public `/verify/resend/`).
   - Inside `try ... finally` while holding the lock, invoke `dispatch_verification_challenge(channel, norm_target, otp, ttl_minutes)`:
     - **Step 5 (Delivery Failure):** Invalidate the newly created challenge (`AuthChallengeToken.objects.filter(id=challenge.id, consumed_at__isnull=True).update(consumed_at=timezone.now())`), **do NOT set the 60-second resend cooldown** (**Step 6**), log internal failure diagnostics, release the temporary lock safely using `lock_owner`, and return retryable `503 DELIVERY_FAILED` without JWTs (**Step 7**; or neutral `202` for public `/verify/resend/` per below).
     - **Successful Delivery:** Set the 60-second resend cooldown (`cache.add(cooldown_key, 1, timeout=60)`), release the temporary lock safely using `lock_owner`, and return `202 Accepted` (`verification_required: true`, `channel`, `target_masked`, `expires_in_seconds`, `resend_cooldown_seconds`) with **no JWTs**.
   - **Ownership-Safe Lock Release:** Redis backend executes atomic Lua compare-and-delete (`if redis.call("GET", KEYS[1]) == ARGV[1] then return redis.call("DEL", KEYS[1]) else return 0 end`); `DatabaseCache`/generic cache reads `cache.get(lock_key)` and calls `cache.delete(lock_key)` only when `hmac.compare_digest(current_val, lock_owner)`. Slow Worker A can never delete a re-acquired lock belonging to Worker B.
   - **Ownership-Safe Atomic Lock Release (Redis & `DatabaseCache`):** Never perform a split `cache.get()` followed by `cache.delete()` on shared production backends (which has an ABA/expiry race where a slow worker can delete a newer worker's re-acquired lock). Implement project-specific atomic release helpers scoped cleanly per backend in `accounts/services/challenges.py`:
     - **Redis (`RedisCache`):** Execute an atomic Lua compare-and-delete script (`if redis.call("GET", KEYS[1]) == ARGV[1] then return redis.call("DEL", KEYS[1]) else return 0 end`) comparing stored owner token to `lock_owner` in a single atomic Redis operation.
     - **PostgreSQL `DatabaseCache` (`django_shared_cache`):** Execute inside `transaction.atomic(using=cache_db)`: compute the exact backend cache key (`cache.make_key`), lock the target row via `SELECT value, expires FROM django_shared_cache WHERE cache_key = %s FOR UPDATE` (on PostgreSQL true row lock), treat missing or already-expired (`expires <= now`) rows as a safe no-op, decode the stored owner value and verify `hmac.compare_digest(stored_owner, lock_owner)` while holding the row lock, and execute `DELETE FROM django_shared_cache WHERE cache_key = %s` **within the same transaction** only when the owner matches. If another worker replaced the lock (`stored_owner != lock_owner`), leave the row untouched and exit cleanly.
     - **Unavailable Cache/DB During Release:** If the atomic release itself fails due to transient cache/database unavailability, catch and log a structured diagnostic (channel + masked target only — never OTPs, passwords, or `lock_owner` tokens) rather than crashing the post-dispatch response path; the short `OTP_DISPATCH_LOCK_TTL_SECONDS = 30`s TTL provides bounded recovery. (`LocMemCache` is strictly `DEBUG=True` single-process dev only.)

### Abandoned Unverified Account Behavior After Delivery Failure
- Because step 3 commits the unverified `User` (`is_active=True`, `email_verified=False`, `phone_verified=False`, zero stores) and step 5 invalidates only the failed `AuthChallengeToken`:
  - The unverified user **cannot** log in (blocked by Phase 2A verification checks).
  - No valid OTP exists for that failed dispatch, and the temporary dispatch lock is released.
  - No 60-second cooldown blocks an immediate retry.
  - On the user's next call via `POST /api/auth/register/` (abandoned-unverified reclaim) or `POST /api/auth/verify/resend/`, the backend creates and commits a fresh `AuthChallengeToken`, updates password/name if re-registering, acquires the dispatch lock, and dispatches a new 6-digit OTP post-commit — even if `PlatformConfig.allow_new_registrations` was subsequently turned `False`.

### Initial Email/Phone Verification (`POST /api/auth/verify/`) & Anti-Enumeration Resend (`POST /api/auth/verify/resend/`)
- **`POST /api/auth/verify/` (`AllowAny` — Exclusively Initial Signup Verification):**
  - Enforces per-IP (`15 / 15 min`) and per-target (`10 / 15 min`) rate limits.
  - Inside `transaction.atomic()` + `select_for_update()` on `(channel, purpose="VERIFY_CONTACT", target=norm_target, consumed_at__isnull=True)`:
    - Rejects immediately (`400 INVALID_OR_EXPIRED_OTP`) if `challenge.user` is inactive, `is_staff`, `is_superuser`, OR **already has any verified factor or link** (`identity.email_verified or identity.phone_verified or identity.google_sub is not None`). Secondary contact challenges created for already-verified users can **never** be verified or exchanged for JWTs through this endpoint.
    - Checks `expires_at > now` and `attempts < max_attempts`.
    - Compares `hmac.compare_digest(token.token_hash, hash_challenge_secret(otp))`.
    - On mismatch: persists incremented `attempts` (`F("attempts") + 1`), marks `consumed_at = now` once `attempts >= max_attempts`, commits increment (never rolled back), and returns `400 INVALID_OR_EXPIRED_OTP`.
    - On match: marks `consumed_at = now`, invalidates sibling `VERIFY_CONTACT` tokens, verifies target uniqueness conflict, sets `email_verified = True` (or `phone_verified = True`), emits non-blocking `CONTACT_VERIFIED` audit log, and returns JWT pair + `user` session payload (`requires_shop_setup: True`).
- **`POST /api/auth/verify/resend/` (`AllowAny` — Pending Initial Signup Resend, Strictly Anti-Enumerating):**
  - Enforces DB-agnostic per-IP (`10 / 15 min`) and per-normalized-target (`5 / 15 min`) request rate limits (`enforce_rate_limit`) **before** any DB query (failing closed `503 CACHE_UNAVAILABLE` if shared cache is unreachable).
  - **Anti-Enumeration Public Uniformity Guarantee:** Unknown emails/phones, already-verified accounts, Google-linked accounts, staff/superuser accounts, eligible pending accounts (dispatched, lock-held, within internal 60s cooldown, or experiencing internal SMTP/SMS failure) MUST ALL return the **identical HTTP `202 Accepted` status and JSON structure** (`target_masked` and `expires_in_seconds` computed solely from request `channel`/`target`). Never expose whether an account exists, whether its contact is verified, whether an OTP was dispatched, or whether external delivery failed.
  - For eligible pending accounts (`not email_verified and not phone_verified and not google_sub and not is_staff and not is_superuser`), works even when `PlatformConfig.allow_new_registrations=False`: enforces internal 60s cooldown + commit-first challenge creation + ownership-safe post-commit dispatch lock -> sets cooldown on success, invalidates challenge and skips cooldown on failure, and logs all delivery failures/lock contentions internally for monitoring & troubleshooting.

---

## 4. Phone OTP Verification & Isolated Secondary Contact Verification

### 4.1 Vendor-Independent Phone OTP Registration
- **SMS Provider Gate:** Checks `is_sms_delivery_configured()` (`bool(getattr(settings, "SMS_DELIVERY_PROVIDER", None))`). Never hard-codes Twilio, MSG91, SNS, or any SMS vendor. India DLT sender IDs/template IDs live strictly inside the external deployment adapter invoked via `.send_sms(phone_number=..., message=...)`. When unset, `/api/auth/onboarding/config/` exposes `channels.phone_otp = false` and phone registration/resend behave safely (returns `503 SMS_DELIVERY_UNAVAILABLE` on `/register/`, and uniform `202` with internal warning on `/verify/resend/`).
- **Phone Normalization:** Uses `normalize_phone(raw_phone, default_country_code="+91")` enforcing `^\+[1-9]\d{7,14}$`.
- **Commit-First & Dispatch-Locked Flow:** Follows Section 3's identical commit-first + post-commit dispatch-lock sequence with a 5-minute TTL (`OTP_PHONE_TTL_MINUTES=5`) and masked phone numbers (`+91******3210`) in responses and logs.

### 4.2 Authenticated Secondary Contact Verification (Completely Separated)
Secondary contact verification is **completely isolated** from anonymous initial registration verification (`/api/auth/verify/`):
- **Dedicated Endpoints:**
  - `POST /api/auth/identity/verify/request/` (`permission_classes = [IsAuthenticated]`)
  - `POST /api/auth/identity/verify/confirm/` (`permission_classes = [IsAuthenticated]`)
- **Strict Rules:**
  1. Both endpoints require valid JWT authentication (`IsAuthenticated`); anonymous requests return `401 Unauthorized`.
  2. `request` rejects `is_staff`/`is_superuser` (`403`), rejects targets already claimed by any other `UserIdentity` (`409 CONTACT_IN_USE`), checks 60s cooldown + outer rate limits + pre-flight lock check, commits `AuthChallengeToken(user=request.user, channel=..., purpose="VERIFY_CONTACT", target=...)` inside `transaction.atomic()`, acquires the post-commit ownership-protected dispatch lock (`auth_dispatch_lock:<channel>:<target_hash>` -> `429 OTP_DISPATCH_IN_PROGRESS` if already held), dispatches post-commit, sets 60s user+target cooldown only upon success (or invalidates challenge + logs + skips cooldown + returns `503 DELIVERY_FAILED` on failure), and safely releases the lock using `lock_owner`.
  3. `confirm` locks `AuthChallengeToken` via `select_for_update()` and **strictly checks `challenge.user_id == request.user.id`** inside the lock. Any mismatch or foreign challenge returns `400 INVALID_OR_EXPIRED_OTP` / `403`.
  4. Re-verifies inside `select_for_update()` on `UserIdentity` that no other identity claimed the email/phone concurrently, then sets `identity.email = norm_email, identity.email_verified = True` (syncing `user.email`) or `identity.phone = norm_phone, identity.phone_verified = True`.
  5. **NEVER issues `access` or `refresh` JWT tokens** — returns only `{ "verified": true, "channel": ..., "identity": { ... } }`.
  6. Meanwhile, unauthenticated `POST /api/auth/verify/` explicitly rejects challenges belonging to users who already have a verified factor, guaranteeing secondary OTPs can never be exploited to mint a new JWT session.

### 4.3 Collision-Safe Internal Username Generation
- Applied uniformly to Email, Phone, and Google registration:
  - `generate_unique_username()` generates `usr_<secrets.token_hex(6)>` (`16` chars, <= Django's `150` char limit, zero PII).
  - Pre-checks `User.objects.filter(username=candidate).exists()` and wraps `User.objects.create_user(...)` inside a savepoint with an `IntegrityError` retry loop (up to 5 retries on `username` collision) before surfacing an error.
  - Preserves Phase 2A login compatibility: existing users continue logging in seamlessly via legacy `username`, normalized verified `email`, or normalized verified `phone`.

---

## 5. Google OAuth Flow (Nonce, Replay, CSRF, OIDC `aud`/`azp` & No Auto-Link)

### 5.1 Challenge Nonce Endpoint (`POST /api/auth/google/challenge/`) & GIS CSRF Protection
Every Google Sign-In or explicit Google Link request requires a fresh server-issued cryptographic nonce bound to its intended flow and client:
- **Nonce Issuance (`POST /api/auth/google/challenge/`):**
  - Request: `{ "flow": "login" | "link", "client_id": "<optional_requested_client_id>" }`
    - `flow="link"` requires authenticated context (`request.user.is_authenticated`) and binds `user_id = request.user.id` into the nonce record (unauthenticated `flow="link"` -> `401`).
    - `client_id` defaults to `settings.GOOGLE_OAUTH_CLIENT_ID` if omitted; if provided, must be in `allowed_client_ids` (`400 INVALID_CLIENT_ID`).
  - Generates 128-bit CSPRNG `nonce = secrets.token_urlsafe(24)`, hashes key `nonce_hash = hashlib.sha256(nonce.encode()).hexdigest()`, and stores JSON in shared cache for `TTL = 300` seconds (5 minutes):
    `auth_google_nonce:<nonce_hash>` -> `{ "flow": flow, "client_id": client_id, "user_id": user_id }`
  - Fails closed (`503`) if shared cache backend is unavailable.
  - **Strict `nonce` Handling:** Backend returns `{ "nonce", "flow", "client_id", "expires_in_seconds" }` (`Cache-Control: no-store`), storing only `auth_google_nonce:<nonce_hash>` in cache, and expects Google Identity Services (`google.accounts.id.initialize({ client_id, nonce, callback })`) to embed that verbatim `nonce` in the signed ID token's `"nonce"` claim. (Never returns an `id_token` from `/challenge/`.)
- **Google GIS CSRF Protection (SPA XHR Callback Mode):**
  - Selected mode: Google Identity Services JavaScript callback (`google.accounts.id.initialize({ client_id, nonce, callback })`) sending JSON `POST` via XHR/fetch rather than GIS HTML form redirect `login_uri`.
  - Protected against Login CSRF & cross-site submission by:
    1. Enforcing strict `CORS_ALLOWED_ORIGINS` + validating `Origin` / `Referer` header when present against configured allowed origins.
    2. Requiring JSON `Content-Type: application/json` (triggers CORS preflight; immune to cross-site HTML form POSTs).
    3. Binding the Google ID token cryptographically to the single-use `nonce` issued by `/api/auth/google/challenge/` (for `flow="link"`, additionally bound to `request.user.id`).
    4. GIS form-POST redirect (`login_uri` with `g_csrf_token` cookie double-submit) is explicitly disabled/not exposed in Phase 2B.

### 5.2 Backend ID Token Verification (`accounts/services/google_oauth.py`)
1. **Config & Rate Limits:**
   - Build `allowed_client_ids` from `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_ALLOWED_CLIENT_IDS`. Return `503 GOOGLE_AUTH_UNAVAILABLE` if empty.
   - Enforce per-IP rate limit (`20 / 15 min`).
2. **Error Classification (Invalid Credential vs Google Transport Failure):**
   - Verify signature, Google public JWKS certificates, and expiration using `google.oauth2.id_token.verify_oauth2_token(id_token, google_requests.Request(), audience=None)`:
     - `ValueError`, malformed JWT, signature failure, expired `exp`, or `GoogleAuthError` (non-transport) -> **`401 Unauthorized` (`GOOGLE_TOKEN_INVALID`)**.
     - `google.auth.exceptions.TransportError`, `requests.RequestException`, `TimeoutError`, DNS/socket errors when fetching Google JWKS certs -> **`503 Service Unavailable` (`GOOGLE_VERIFICATION_TEMPORARILY_UNAVAILABLE`)**.
3. **OIDC-Aware Claims Validation (`iss`, `aud`, `azp`, `email_verified`):**
   - `iss` must be in `("accounts.google.com", "https://accounts.google.com")`.
   - Extract `raw_aud = payload.get("aud")`; normalize to `aud_list = [a for a in (raw_aud if isinstance(raw_aud, list) else [raw_aud]) if isinstance(a, str) and a.strip()]`.
   - `aud_list` must be non-empty, and all entries (or matching client audiences per configuration) must validate cleanly against configured `allowed_client_ids` (`401 GOOGLE_TOKEN_INVALID` if no valid allowed audience matches).
   - **Single-Audience vs. Multi-Audience `azp` Validation (OIDC Core 1.0):**
     - **Single-audience token (`len(aud_list) == 1`) with `azp` absent:** **Valid.** Never reject a valid single-audience Google ID token solely because `azp` is omitted.
     - **Single-audience token (`len(aud_list) == 1`) with `azp` present:** Validate `azp` is a non-empty string in `allowed_client_ids` and adheres to the authorized-presenter relationship (`azp == aud_list[0]` or `azp` authorized in `allowed_client_ids` for the configured client set); otherwise reject `401 GOOGLE_TOKEN_INVALID`.
     - **Multi-audience token (`len(aud_list) > 1`):** `azp` is **REQUIRED** under OIDC. If `azp` is missing/empty OR `azp not in allowed_client_ids`, reject immediately with **`401 GOOGLE_TOKEN_INVALID`**.
   - Require non-empty `sub`, non-empty `email`, and `payload.get("email_verified") is True`; otherwise **`403 GOOGLE_EMAIL_UNVERIFIED`**.
4. **Nonce Validation & Atomic Replay Protection Across Workers:**
   - **Step A (Nonce Lookup & Validation):** Extract `token_nonce = payload.get("nonce")`. If missing/empty, reject `401 GOOGLE_NONCE_INVALID`. (If the client optionally echoed `"nonce"` in the request body, assert constant-time equality with `token_nonce`.) Hash `nonce_hash = hashlib.sha256(token_nonce.encode()).hexdigest()` and read cache record `auth_google_nonce:<nonce_hash>`. If missing or expired -> **`401 GOOGLE_NONCE_INVALID`**.
   - **Step B (Flow, Client & Presenter Binding Check):** Assert `record["flow"] == expected_flow`; validate `record["client_id"] in aud_list` (or for authorized presenter tokens, `payload.get("azp") == record["client_id"]` when `record["client_id"]` represents the presenting client in an approved multi-client setup); and for `"link"` assert `record["user_id"] == request.user.id`. Mismatch -> `401 GOOGLE_NONCE_MISMATCH`.
   - **Step C (Atomic Single-Use Nonce Consumption):** Reserve `cache.add(f"auth_google_nonce_used:{nonce_hash}", 1, timeout=300)` AND delete `auth_google_nonce:{nonce_hash}` (fails closed `503` if cache unavailable). Because `cache.add` is atomic on both Redis (`SET NX`) and PostgreSQL `DatabaseCache`, two concurrent Gunicorn workers racing with the same nonce cannot both succeed — the loser gets `False` -> **`401 GOOGLE_NONCE_REPLAYED`**.
   - **Step D (Token/JTI Replay Guard):** Reserve `token_key = payload.get("jti") or hashlib.sha256(id_token.encode()).hexdigest()`, `ttl = max(1, int(payload["exp"] - time.time()))`, via `cache.add(f"auth_google_replay:{hash_str(token_key)}", 1, timeout=ttl)`. Failure -> **`401 GOOGLE_TOKEN_REPLAYED`**; cache outage -> **`503`**.

### 5.3 Public Google Auth Resolution (`POST /api/auth/google/`) — NO Automatic Email Linking
Inside `transaction.atomic()` with `select_for_update()`:
1. **Case A — Returning Google User (`UserIdentity.objects.select_for_update().filter(google_sub=sub).first()`):**
   - Reject if `user.is_active is False`, `user.is_staff`, or `user.is_superuser` (`403`).
   - Permitted even if `PlatformConfig.allow_new_registrations=False`.
   - Issue JWT pair + session payload (`200 OK`, `is_new_user: false`).
2. **Case B — Existing Local Account Matching Normalized Email (Strictly NO Automatic Linking):**
   - Query `UserIdentity.objects.select_for_update().filter(email=norm_email)` and `User.objects.filter(email__iexact=norm_email)`.
   - If **any** local user/identity exists with that normalized email (whether verified or unverified, password-based, or holding another `google_sub`):
     - If matched user is staff/superuser -> `403 FORBIDDEN`.
     - If holding a different `google_sub != sub` -> **`409 Conflict` (`GOOGLE_ACCOUNT_MISMATCH`)**.
     - Otherwise -> **`409 Conflict` (`ACCOUNT_LINK_REQUIRED`)**: `"An account with this email already exists. Please sign in with your password and link Google from account settings."`
   - Public `POST /api/auth/google/` **never** links `google_sub` to a pre-existing password account based on matching email.
3. **Case C — Brand-New Google Registration:**
   - Reached only when neither `google_sub` nor normalized `email` matches any existing account.
   - Check `is_public_registration_enabled()` (`PlatformConfig.allow_new_registrations`). If `False`, reject `403 REGISTRATION_DISABLED`.
   - Create `User(username=generate_unique_username(), email=norm_email, ...)` with `user.set_unusable_password()` and `UserIdentity(user=user, email=norm_email, email_verified=True, google_sub=sub)` inside savepoint `IntegrityError` handling for concurrent duplicate races.
   - Emit non-blocking `GOOGLE_AUTH_SUCCESS` / `USER_REGISTERED` audit log and issue JWT pair + session payload (`201 Created`, `is_new_user: true`).

### 5.4 Explicit Authenticated Google Linking (`POST /api/auth/google/link/` & `/unlink/`)
- **`POST /api/auth/google/link/` (`IsAuthenticated`):**
  - Requires authenticated user; blocks `is_staff`/`is_superuser` (`403`).
  - Verifies Google ID token with `expected_flow="link"` (bound nonce tied to `request.user.id` + OIDC `aud`/`azp` + `jti` replay protection).
  - Inside `transaction.atomic()` + `select_for_update()`:
    - Ensures `google_sub` is not owned by another `UserIdentity` (`409 GOOGLE_ALREADY_LINKED_TO_OTHER_ACCOUNT`).
    - Ensures `identity.google_sub` is `None` (or already equals `sub`; mismatch -> `409 GOOGLE_ACCOUNT_MISMATCH`).
    - Ensures email ownership safety: if `identity.email` is already set, `norm_google_email` must equal `identity.email` (`409 GOOGLE_EMAIL_MISMATCH`); if `identity.email` is `None` (e.g., phone-only user), verifies `norm_google_email` is unoccupied and sets `identity.email = norm_google_email, identity.email_verified = True` and syncs `user.email`.
    - Sets `identity.google_sub = sub`, saves, emits audit event, returns `200 OK` updated `identity` view (**does not mint new JWTs**).
- **`POST /api/auth/google/unlink/` (`IsAuthenticated`):**
  - Allowed only if `user.has_usable_password()` and (`identity.email_verified` or `identity.phone_verified`); otherwise returns `400 LAST_AUTH_METHOD_CANNOT_BE_REMOVED`.

---

## 6. Account Linking and Conflict Scenarios Matrix

Every check executes inside `transaction.atomic()` with `select_for_update()`:

| Scenario | State Detected | Action & Status | Rationale |
|---|---|---|---|
| **1. Returning Google User** | `UserIdentity.google_sub == sub` (non-staff, active) | Issue JWTs (`200 OK`, `is_new_user: false`) | Immutable Google `sub`; works even when new registrations close. |
| **2. Existing Local Account Email Match on Public Google Sign-In** | No `google_sub` match, existing `UserIdentity.email == email` or legacy `User.email == email` (verified or unverified) | **Reject `409 ACCOUNT_LINK_REQUIRED`** (zero automatic linking) | Eliminates silent merging into local password accounts; requires authenticated explicit linking. |
| **3. Different `google_sub` on Email Match** | Existing `UserIdentity.email == email` has `google_sub != sub` | **Reject `409 GOOGLE_ACCOUNT_MISMATCH`** | Prevents hijacking an existing Google binding. |
| **4. Explicit Authenticated Google Link (`POST /api/auth/google/link/`)** | Validated token (`flow="link"`, nonce bound to `request.user.id` and validated `aud`/presenter relationship), `sub` unused, email matches or phone-only email unoccupied | Save `google_sub = sub` (`200 OK`, identity summary only — no JWT minting) | Authenticated user explicitly authorizes binding their verified Google identity. |
| **5. Authenticated Google Unlink (`POST /api/auth/google/unlink/`)** | Authenticated user with password + another verified factor | Clear `google_sub` (`200 OK`); reject `400` if no fallback factor | Prevents permanent lockout. |
| **6. Authenticated Secondary Contact Verification (`POST /api/auth/identity/verify/*`)** | Authenticated user verifies secondary phone or email OTP (`challenge.user_id == request.user.id`) | Set `email_verified=True` or `phone_verified=True` (`200 OK`, **never issues JWTs**) | Completely isolated from public signup verification. |
| **7. Secondary/Verified Account OTP Submitted to Public `/api/auth/verify/`** | `challenge.user` already has verified contact or `google_sub` | **Reject `400 INVALID_OR_EXPIRED_OTP`** | Blocks unauthenticated callers from using secondary OTPs to mint JWTs. |
| **8. Staff / Superuser Isolation** | Matched user is `is_staff` or `is_superuser` | Block across register, verify, Google login, and Google link (`403`/`409`) | Keeps platform admins isolated from public auth flows. |

---

## 7. API Endpoint Specifications (Request / Response Examples)

> Exact exempt prefixes in `TenantScopingMiddleware.EXEMPT_PREFIXES`: `/api/auth/register/`, `/api/auth/verify/`, `/api/auth/google/`, `/api/auth/identity/`, `/api/auth/onboarding/config/`.
> Never include `password`, raw `otp`, `google_sub`, or unverified secrets in any response or error payload.

### 7.1 `GET /api/auth/onboarding/config/`
- **Permission:** `AllowAny`
- **Success Response `200 OK`:**
```json
{
  "registration_enabled": true,
  "channels": {
    "email_otp": true,
    "phone_otp": false,
    "google_oauth": true
  },
  "google_client_id": "1234567890-abc.apps.googleusercontent.com",
  "otp_length": 6,
  "resend_cooldown_seconds": 60
}
```

### 7.2 `POST /api/auth/register/` *(Initial Signup Only)*
- **Permission:** `AllowAny`
- **Request (Email Signup):**
```json
{
  "channel": "EMAIL",
  "email": "owner@aravindtraders.in",
  "password": "StrongPassword#2026",
  "full_name": "Aravind Kumar"
}
```
- **Request (Phone Signup):**
```json
{
  "channel": "PHONE",
  "phone": "9876543210",
  "password": "StrongPassword#2026",
  "full_name": "Aravind Kumar"
}
```
- **Success Response `202 Accepted` (Metadata + Masked Target Only; No Password, No JWTs):**
```json
{
  "verification_required": true,
  "channel": "PHONE",
  "target_masked": "+91******3210",
  "expires_in_seconds": 300,
  "resend_cooldown_seconds": 60,
  "detail": "Verification code sent. Enter the 6-digit code to activate your account."
}
```
- **Errors:** `400 VALIDATION_ERROR` (invalid email/E.164 phone or `AUTH_PASSWORD_VALIDATORS` failure), `403 REGISTRATION_DISABLED`, `409 ACCOUNT_ALREADY_EXISTS`, `429 RESEND_COOLDOWN_ACTIVE` / `429 OTP_DISPATCH_IN_PROGRESS` / `429 RATE_LIMIT_EXCEEDED`, `503 DELIVERY_UNAVAILABLE` / `503 DELIVERY_FAILED` / `503 CACHE_UNAVAILABLE` (failed delivery does NOT set resend cooldown).

### 7.3 `POST /api/auth/verify/` *(Exclusively Initial Unverified Signup Activation)*
- **Permission:** `AllowAny`
- **Security Constraint:** Rejects (`400 INVALID_OR_EXPIRED_OTP`) any challenge belonging to a user who already has `email_verified=True`, `phone_verified=True`, or `google_sub != None`. Never accepts authenticated secondary contact challenges.
- **Request:**
```json
{
  "channel": "EMAIL",
  "target": "owner@aravindtraders.in",
  "otp": "482910"
}
```
- **Success Response `200 OK` (JWT Pair Issued Only Upon Initial Activation):**
```json
{
  "access": "<jwt_access>",
  "refresh": "<jwt_refresh>",
  "user": {
    "id": 42,
    "username": "usr_7a91f0c2e8b1",
    "email": "owner@aravindtraders.in",
    "email_verified": true,
    "phone": null,
    "phone_verified": false,
    "active_store_id": null,
    "role": null,
    "stores": [],
    "has_store": false,
    "requires_shop_setup": true
  }
}
```
- **Errors:** `400 INVALID_OR_EXPIRED_OTP`, `409 CONTACT_ALREADY_VERIFIED_ELSEWHERE`, `429 RATE_LIMIT_EXCEEDED`, `503 CACHE_UNAVAILABLE`.

### 7.4 `POST /api/auth/verify/resend/` *(Pending Initial Signup Resend — Strictly Anti-Enumerating)*
- **Permission:** `AllowAny`
- **Behavior:** Allowed even when `PlatformConfig.allow_new_registrations=False` so already-registered unverified users can complete verification. Returns the **identical `202 Accepted` status and JSON structure** across unknown targets, verified accounts, Google-linked accounts, staff/superuser accounts, pending targets (whether dispatched, held by temporary dispatch lock, or within internal 60s cooldown), and internal delivery-failure cases (delivery failures are logged internally only). Enforces pre-lookup IP/target request rate limits (`429 RATE_LIMIT_EXCEEDED`) and fails closed on cache outages (`503 CACHE_UNAVAILABLE`).
- **Request:**
```json
{
  "channel": "EMAIL",
  "target": "owner@aravindtraders.in"
}
```
- **Success Response `202 Accepted` (Identical Public Structure for All Valid Target Shapes; No JWTs):**
```json
{
  "verification_required": true,
  "channel": "EMAIL",
  "target_masked": "ow***@aravindtraders.in",
  "expires_in_seconds": 600,
  "resend_cooldown_seconds": 60,
  "detail": "If a pending unverified account matches this contact, a verification code will be processed shortly."
}
```
- **Errors:** `400 VALIDATION_ERROR` (malformed channel/email/phone format only), `429 RATE_LIMIT_EXCEEDED` (request-based IP/target cap), `503 CACHE_UNAVAILABLE` (shared rate-limit/lock cache unreachable). Never exposes `503 DELIVERY_FAILED`, `429 RESEND_COOLDOWN_ACTIVE`, `404`, or `409` per target.

### 7.5 `POST /api/auth/identity/verify/request/` & `POST /api/auth/identity/verify/confirm/` *(Secondary Contact Verification)*
- **Permission:** `IsAuthenticated` on both endpoints (`401 UNAUTHORIZED` if unauthenticated; `403 FORBIDDEN` if `is_staff`/`is_superuser`).
- **`POST /api/auth/identity/verify/request/` Request:**
```json
{
  "channel": "PHONE",
  "target": "9876543210"
}
```
- **`POST /api/auth/identity/verify/request/` Success Response `202 Accepted` (No JWTs):**
```json
{
  "verification_required": true,
  "channel": "PHONE",
  "target_masked": "+91******3210",
  "expires_in_seconds": 300,
  "resend_cooldown_seconds": 60,
  "detail": "Verification code sent to confirm your secondary contact."
}
```
- **`POST /api/auth/identity/verify/confirm/` Request:**
```json
{
  "channel": "PHONE",
  "target": "9876543210",
  "otp": "482910"
}
```
- **`POST /api/auth/identity/verify/confirm/` Success Response `200 OK` (Identity Status Only — NEVER Emits `access` or `refresh` JWTs):**
```json
{
  "verified": true,
  "channel": "PHONE",
  "identity": {
    "email": "owner@aravindtraders.in",
    "email_verified": true,
    "phone": "+919876543210",
    "phone_verified": true,
    "google_linked": false,
    "has_usable_password": true
  }
}
```
- **Errors:** `400 INVALID_OR_EXPIRED_OTP`, `401 UNAUTHORIZED`, `403 FORBIDDEN` (challenge ownership mismatch or privileged user), `409 CONTACT_IN_USE`, `429 RESEND_COOLDOWN_ACTIVE` / `429 OTP_DISPATCH_IN_PROGRESS` / `429 RATE_LIMIT_EXCEEDED`, `503 DELIVERY_UNAVAILABLE` / `503 DELIVERY_FAILED` / `503 CACHE_UNAVAILABLE`.

### 7.6 `POST /api/auth/google/challenge/` & `POST /api/auth/google/`
- **`POST /api/auth/google/challenge/`**
  - **Permission:** `AllowAny` for `flow="login"`; `IsAuthenticated` required when `flow="link"` (`401` if anonymous).
  - **Request:**
```json
{
  "flow": "login",
  "client_id": "1234567890-abc.apps.googleusercontent.com"
}
```
  - **Success Response `200 OK` (`Cache-Control: no-store`; Contains Nonce, Flow, Client ID & Expiry Only — Never Contains an ID Token):**
```json
{
  "nonce": "n9pL_Q2xR7wK4mV8zB3cJ1tH9yF6sD4kA",
  "flow": "login",
  "client_id": "1234567890-abc.apps.googleusercontent.com",
  "expires_in_seconds": 300
}
```
  - **Errors:** `400 INVALID_FLOW_OR_CLIENT_ID`, `401 UNAUTHORIZED`, `429 RATE_LIMIT_EXCEEDED`, `503 GOOGLE_AUTH_UNAVAILABLE` / `503 CACHE_UNAVAILABLE`.
- **`POST /api/auth/google/`**
  - **Permission:** `AllowAny`
  - **Request (Contains Google ID Token Carrying Signed Server Nonce):**
```json
{
  "id_token": "<google_gis_credential_jwt>"
}
```
  - **Success Response `200 OK` (Returning `google_sub` User) or `201 Created` (Brand-New Google Signup When `allow_new_registrations=True`):**
```json
{
  "access": "<jwt_access>",
  "refresh": "<jwt_refresh>",
  "is_new_user": true,
  "user": {
    "id": 43,
    "username": "usr_3b8d10e4c9a2",
    "email": "aravind@gmail.com",
    "email_verified": true,
    "phone": null,
    "phone_verified": false,
    "active_store_id": null,
    "role": null,
    "stores": [],
    "has_store": false,
    "requires_shop_setup": true
  }
}
```
  - **Errors:** `400 VALIDATION_ERROR`, `401 GOOGLE_TOKEN_INVALID` (invalid signature/exp/`aud`/unapproved or missing multi-audience `azp`) / `401 GOOGLE_NONCE_INVALID` / `401 GOOGLE_NONCE_MISMATCH` / `401 GOOGLE_NONCE_REPLAYED` / `401 GOOGLE_TOKEN_REPLAYED`, `403 GOOGLE_EMAIL_UNVERIFIED` / `403 REGISTRATION_DISABLED` / `403 FORBIDDEN`, `409 ACCOUNT_LINK_REQUIRED` (existing local email match — no auto-linking) / `409 GOOGLE_ACCOUNT_MISMATCH`, `429 RATE_LIMIT_EXCEEDED`, `503 GOOGLE_VERIFICATION_TEMPORARILY_UNAVAILABLE` / `503 GOOGLE_AUTH_UNAVAILABLE` / `503 CACHE_UNAVAILABLE`.

### 7.7 `GET /api/auth/identity/`, `POST /api/auth/google/link/`, & `POST /api/auth/google/unlink/`
- **Permission:** `IsAuthenticated` on all three endpoints.
- **`GET /api/auth/identity/` Success Response `200 OK` (Identity Status Only — No JWTs):**
```json
{
  "identity": {
    "email": "owner@aravindtraders.in",
    "email_verified": true,
    "phone": "+919876543210",
    "phone_verified": true,
    "google_linked": false,
    "has_usable_password": true
  }
}
```
- **`POST /api/auth/google/link/` Request:**
```json
{
  "id_token": "<google_gis_credential_jwt>"
}
```
- **`POST /api/auth/google/link/` Success Response `200 OK` (Identity Status Only — No JWTs):**
```json
{
  "linked": true,
  "identity": {
    "email": "owner@aravindtraders.in",
    "email_verified": true,
    "phone": "+919876543210",
    "phone_verified": true,
    "google_linked": true,
    "has_usable_password": true
  }
}
```
  - **Errors:** `401` invalid/replayed token or unbound nonce (`flow="link"` + `request.user.id`), `403 FORBIDDEN` (unverified Google email or staff user), `409 GOOGLE_ALREADY_LINKED_TO_OTHER_ACCOUNT` / `409 GOOGLE_EMAIL_MISMATCH` / `409 GOOGLE_ACCOUNT_MISMATCH`, `503` transport/cache unavailable.
- **`POST /api/auth/google/unlink/` Request:** `{}` -> **Response `200 OK`:** `{ "linked": false, "identity": { ... } }` (or `400 LAST_AUTH_METHOD_CANNOT_BE_REMOVED`).

---

## 8. Database Changes & Migration Numbering

- **Existing Phase 2A Migrations Confirmed (`backend/accounts/migrations/`):**
  - `0001_initial.py`
  - `0002_authchallengetoken_useridentity.py`
  - `0003_backfill_user_identities.py`
  - `0004_create_shared_cache_table.py`
- **Phase 2B Schema Target — Zero Schema Migrations:**
  - `UserIdentity` already defines normalized unique nullable `email`, `email_verified`, `phone`, `phone_verified`, `google_sub`, and `initial_trial_consumed`.
  - `AuthChallengeToken` already defines `user`, `channel`, `purpose` (`"VERIFY_CONTACT"`, `"PASSWORD_RESET"`), `target`, `token_hash`, `expires_at`, `attempts`, `max_attempts`, `consumed_at`, and index `acct_chg_lookup_idx`.
  - Derived states (`google_linked = bool(identity.google_sub)`, `has_usable_password = user.has_usable_password()`) require no new columns.
  - **Migration Numbering Rule:** Migrations `0001` through `0004` already exist. Never reuse `0002`–`0004`. If an unforeseen schema change ever becomes strictly required during implementation, it MUST start at **`0005_...`** or higher.
  - **Housekeeping Management Command:** Add `cleanup_expired_auth_challenges` to batch-delete expired/consumed `AuthChallengeToken` rows older than N days.

---

## 9. Backend Implementation Tasks

1. **`accounts/services/notifications.py`:**
   - Add `dispatch_verification_challenge(channel, target, raw_otp, ttl_minutes)` and `mask_contact_target(channel, target)`. Keep SMS completely vendor-independent via `settings.SMS_DELIVERY_PROVIDER`.
2. **`accounts/services/challenges.py`:**
   - Update `create_auth_challenge(...)` to issue a 6-digit CSPRNG OTP (`secrets.randbelow(1_000_000):06d`) when `purpose == "VERIFY_CONTACT"` for both `EMAIL` and `PHONE`, preserving 32-byte URL-safe tokens for `EMAIL` + `PASSWORD_RESET`.
   - Split OTP verification into two strictly separate functions:
     - `verify_initial_registration_challenge(channel, target, otp)` — for anonymous signup activation only; refuses any user who already has a verified email, verified phone, or `google_sub`.
     - `verify_secondary_contact_challenge(user, channel, target, otp)` — for authenticated users only; enforces `challenge.user_id == user.id` under `select_for_update()` and returns updated identity without issuing JWTs.
   - Add ownership-safe temporary dispatch lock helpers (`acquire_otp_dispatch_lock`, `release_otp_dispatch_lock` using unique `lock_owner` + Redis Lua CAS-delete / verified DB-cache delete) plus cooldown helpers (`is_resend_cooldown_active`, `set_resend_cooldown`) ensuring cooldown is set **only after successful delivery**.
   - Add atomic, ownership-safe temporary dispatch lock helpers (`acquire_otp_dispatch_lock`, `release_otp_dispatch_lock`) using unique `lock_owner` tokens with Redis Lua compare-and-delete (`GET` + `DEL`) and a project-specific atomic `DatabaseCache` release (`transaction.atomic()` + `SELECT ... FOR UPDATE` on `django_shared_cache` -> verify unexpired & `hmac.compare_digest` -> `DELETE` inside the same transaction), plus cooldown helpers (`is_resend_cooldown_active`, `set_resend_cooldown`) ensuring cooldown is set **only after successful delivery**.
3. **`accounts/services/identity.py`:**
   - Add collision-safe `generate_unique_username()` and `create_user_with_unique_username(...)` with savepoint `IntegrityError` retry loop, preserving existing `username`/email/phone login behavior.
   - Extract `build_auth_session_payload(user, identity)` from `CustomTokenObtainPairSerializer` so login, initial `/api/auth/verify/`, and `/api/auth/google/` emit identical token + user payloads.
4. **`accounts/services/registration.py` (new module):**
   - Implement `is_public_registration_enabled()` (fails closed on MongoDB outage).
   - Implement `register_public_user(...)` enforcing commit-first challenge creation -> post-commit ownership-locked dispatch -> `429 OTP_DISPATCH_IN_PROGRESS` if locked -> failed-delivery invalidation without cooldown -> retryable `503`, plus `IntegrityError` savepoint race recovery.
   - Implement `resend_initial_verification_otp(...)` (works when `allow_new_registrations=False` for pending users, enforces dispatch lock + cooldown internally, logs internal delivery errors/lock hits, and always returns identical anti-enumeration `202 Accepted` for valid target shapes).
   - Implement `request_secondary_contact_verification(user, channel, target, request)` for authenticated secondary additions with the same post-commit ownership lock & delivery recovery.
5. **`accounts/services/google_oauth.py` (new module):**
   - Implement `issue_google_nonce(flow, client_id, user=None)` & `validate_and_consume_google_nonce(...)` using atomic `cache.add` consumption guard across Redis/DatabaseCache.
   - Implement `reserve_google_replay_guard(payload, raw_token)` via atomic `cache.add` in shared cache (`503` if cache unreachable).
   - Implement `verify_google_id_token(id_token, expected_flow, expected_nonce_user=None)` validating certs, `iss`, OIDC-aware `aud` + optional single-audience/mandatory multi-audience `azp`, `exp`, `email_verified=True`, `nonce`, and replay, classifying invalid credentials (`401`/`403`) vs network transport failures (`503`).
   - Implement `authenticate_with_google(id_token, request)` (returning `google_sub` allowed; **existing local email match -> `409 ACCOUNT_LINK_REQUIRED`**; brand-new gated user creation; staff blocked) and `link_google_account(user, id_token, request)` / `unlink_google_account(user, request)`.
6. **`accounts/serializers.py`, `accounts/views.py`, `accounts/urls.py`, `config/middleware.py`, `settings.py`, `requirements.txt`:**
   - Add serializers & views for `/onboarding/config/`, `/register/`, `/verify/`, `/verify/resend/`, `/identity/`, `/identity/verify/request/`, `/identity/verify/confirm/`, `/google/challenge/`, `/google/`, `/google/link/`, `/google/unlink/`.
   - Update `TenantScopingMiddleware.EXEMPT_PREFIXES`.
   - Add `google-auth>=2.29.0` to `requirements.txt` and `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_ALLOWED_CLIENT_IDS`, `OTP_EMAIL_TTL_MINUTES=10`, `OTP_PHONE_TTL_MINUTES=5`, `OTP_RESEND_COOLDOWN_SECONDS=60`, `OTP_DISPATCH_LOCK_TTL_SECONDS=30`, `GOOGLE_NONCE_TTL_SECONDS=300` to `settings.py`.
7. **`accounts/management/commands/cleanup_expired_auth_challenges.py`:**
   - Batch cleanup management command (`--days`, `--dry-run`).

---

## 10. Minimal Frontend Integration Tasks (Phase 2B Auth-Only Scope)

> **Explicit Scope Boundary:** Full `/register` page UI, Email/Phone signup tabs, multi-step registration UX, dedicated OTP screen, OTP countdown & resend UI, and onboarding UX belong exclusively to **Phase 2D**. Shop creation and 14-day trial activation belong to **Phase 2C**.

Phase 2B includes **only** the minimal frontend changes required to authenticate against the new backend endpoints:
1. **`frontend/src/services/api.js`:**
   - Add auth API client helpers: `getOnboardingConfig()`, `registerAccount(payload)`, `verifyInitialOtp(payload)`, `resendInitialOtp(payload)`, `requestSecondaryVerification(payload)`, `confirmSecondaryVerification(payload)`, `issueGoogleChallenge(payload)`, `googleAuth(payload)`, `linkGoogleAccount(payload)`, `unlinkGoogleAccount()`, and `getIdentityStatus()`.
2. **`frontend/src/context/AuthContext.jsx`:**
   - Factor shared `completeTokenAuth(authData)` helper reused by `login()` and `loginWithGoogle(idToken)`.
   - Guard store-scoped initialization so authenticated users with `requires_shop_setup === true` do not trigger failing store-required fetches while awaiting Phase 2C/2D onboarding UI.
3. **`frontend/src/pages/Login/Login.jsx` (Minimal Google Auth Integration):**
   - Conditionally render a minimal Google Sign-In trigger when `/api/auth/onboarding/config/` indicates `channels.google_oauth === true` and `google_client_id` is configured:
     1. Calls `POST /api/auth/google/challenge/` (`flow: "login"`).
     2. Initializes GIS callback with the returned `nonce`.
     3. Posts the resulting `id_token` to `POST /api/auth/google/`.
     4. Displays `409 ACCOUNT_LINK_REQUIRED` cleanly if the Google email already belongs to a local password account.

---

## 11. Environment Variables & External Configuration

| Variable | Side | Purpose | Default / Example |
|---|---|---|---|
| `GOOGLE_OAUTH_CLIENT_ID` | Backend | Primary Google OAuth Web Client ID | `""` (disabled if unset) |
| `GOOGLE_OAUTH_ALLOWED_CLIENT_IDS` | Backend | Comma-separated authorized client IDs checked against `aud` and (when present/multi-aud) `azp` | `""` |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | Backend | SMTP delivery config for Email OTP | Existing Phase 2A config |
| `SMS_DELIVERY_PROVIDER` | Backend | Dotted path to vendor-independent adapter implementing `.send_sms(phone_number, message)` | `None` (Phone OTP disabled until set) |
| `REDIS_URL` | Backend | Shared cache backend (`RedisCache`, else PostgreSQL `DatabaseCache` in prod) for rate limits, cooldowns, dispatch locks, Google nonces, and `jti` replay protection | Existing Phase 2A config |
| `OTP_EMAIL_TTL_MINUTES` | Backend | Email OTP expiry minutes | `10` |
| `OTP_PHONE_TTL_MINUTES` | Backend | Phone OTP expiry minutes | `5` |
| `OTP_RESEND_COOLDOWN_SECONDS` | Backend | Post-delivery per-target OTP resend cooldown | `60` |
| `OTP_DISPATCH_LOCK_TTL_SECONDS` | Backend | Short post-commit mutual-exclusion TTL preventing concurrent duplicate OTP sends | `30` |
| `GOOGLE_NONCE_TTL_SECONDS` | Backend | Single-use Google challenge nonce TTL | `300` |

### External Setup Notes
- **Google Cloud Console:** OAuth Consent Screen, Web Client ID, Authorized JavaScript Origins, and `Cross-Origin-Opener-Policy: same-origin-allow-popups` where GIS popup/One Tap is used.
- **SMTP Provider:** Verified domain with SPF/DKIM/DMARC.
- **SMS Provider (Deferred Until Configured):** Vendor-independent adapter handles India DLT template/sender requirements externally; keep `SMS_DELIVERY_PROVIDER` unset in production until ready so Phone OTP remains safely disabled.

---

## 12. Security Threat Analysis

| Threat | Vector | Mitigation |
|---|---|---|
| **Secondary OTP Minting JWTs / Session Takeover** | Unauthenticated attacker submits OTP for a user's secondary contact via `POST /api/auth/verify/` | Public `/api/auth/verify/` strictly rejects any user already owning a verified contact or `google_sub`. Secondary verification runs solely on `IsAuthenticated` `/api/auth/identity/verify/confirm/`, enforces `challenge.user_id == request.user.id`, and **never** emits JWTs. |
| **Unauthorized Google Linking via Email Match** | Attacker uses a matching email on Google to hijack/merge into an existing local password account | Public `POST /api/auth/google/` NEVER auto-links existing local accounts on email match (`409 ACCOUNT_LINK_REQUIRED`). Linking requires an authenticated password/phone session + explicit `POST /api/auth/google/link/`. |
| **Google ID Token & Nonce Replay / Login CSRF** | Captured ID token replayed or injected cross-site | Server-issued single-use `nonce` bound to `{flow, client_id, user_id?}` with atomic `cache.add` consumption guard + atomic `jti`/token-digest replay guard across shared workers + CORS/JSON header validation. |
| **Multi-Client `azp` Confused-Deputy Attack** | Multi-audience or presenter token minted for an unapproved client | Validate `aud` against `allowed_client_ids`; allow valid single-audience tokens without `azp`; require and validate `azp` on multi-audience tokens and whenever `azp` is present; keep nonce `client_id` aligned with validated `aud`/presenter relationship. |
| **Concurrent Duplicate OTP Dispatch** | Simultaneous `/register/`, `/verify/resend/`, or secondary `/identity/verify/request/` calls triggering duplicate SMTP/SMS sends | Shared-cache `cache.add()` dispatch lock (`OTP_DISPATCH_LOCK_TTL_SECONDS=30`) with unique `lock_owner` ownership release; fail closed `503` if cache unavailable; distinct from 60s resend cooldown. |
| **Concurrent Duplicate OTP Dispatch** | Simultaneous `/register/`, `/verify/resend/`, or secondary `/identity/verify/request/` calls triggering duplicate SMTP/SMS sends or ABA lock-release races | Shared-cache `cache.add()` dispatch lock (`OTP_DISPATCH_LOCK_TTL_SECONDS=30`) with atomic `lock_owner` release (Redis Lua CAS-delete or `DatabaseCache` `transaction.atomic()` + `SELECT ... FOR UPDATE` verify-and-delete on `django_shared_cache`); fail closed `503` if cache unavailable pre-dispatch; distinct from 60s resend cooldown. |
| **Account Enumeration via `/api/auth/verify/resend/`** | Probing `/verify/resend/` for status codes or error text across unknown, verified, staff, pending, cooldown, or failed-delivery targets | Always return identical `202 Accepted` status and payload for valid request shapes; never disclose whether OTP sent or failed; log delivery failures internally; keep request-only rate limits active. |
| **Pre-Commit OTP Dispatch Ghost Tokens** | DB transaction rolls back after email/SMS already sent | Strict commit-first order (Section 3): OTP dispatch executes ONLY after `transaction.atomic()` commits successfully. |
| **False Cooldown DoS / Unverified Account Stranding** | Transient SMTP/SMS failure triggers a 60s lock or blocks pending users after registration closes | Failed dispatch invalidates challenge immediately, releases lock safely, and skips 60s cooldown; pending users can still resend/verify even when `allow_new_registrations=False`. |
| **OTP Brute Force & Concurrent Replay** | Guessing 6-digit codes or racing concurrent verify requests | Persistent `attempts` counter (`max_attempts=5`) never rolled back, `select_for_update()` locking on `AuthChallengeToken`, short TTLs, and shared worker rate limits (`503` fail closed if cache down). |
| **Staff / Superuser Escalation** | Public signup/OTP/Google endpoints interacting with admin accounts | Hard block on `is_staff` and `is_superuser` across every Phase 2B service and endpoint. |

---

## 13. Failure and Recovery Scenarios

1. **DB Transaction Failure Before Dispatch:** `transaction.atomic()` rolls back -> external email/SMS dispatch and dispatch lock acquisition are never invoked; zero phantom OTPs leave the server.
2. **Concurrent Duplicate Send Request While Dispatch In Flight:** Second worker sees `cache.add(lock_key, lock_owner)` fail -> does NOT call SMTP/SMS, invalidates any redundant uncommitted-dispatch token, leaves first worker's lock untouched, returns `429 OTP_DISPATCH_IN_PROGRESS` (`/register/`, `/identity/verify/request/`) or neutral `202` (`/verify/resend/`).
3. **DB Succeeds, External Delivery Fails (`SMTP` / `SMS` Down):** Committed challenge is marked `consumed_at=now` immediately; 60s resend cooldown is **not** set; ownership-safe lock release clears only this caller's `lock_owner`; `/register/` and `/identity/verify/request/` return retryable `503 DELIVERY_FAILED` (no JWTs), while `/verify/resend/` logs the failure internally and returns uniform `202 Accepted`. User's unverified account shell remains inactive for login and can retry immediately on the next call.
3. **DB Succeeds, External Delivery Fails (`SMTP` / `SMS` Down):** Committed challenge is marked `consumed_at=now` immediately; 60s resend cooldown is **not** set; atomic ownership-safe lock release clears only this caller's `lock_owner` (`Redis` Lua or `DatabaseCache` `SELECT ... FOR UPDATE` within `transaction.atomic()`); `/register/` and `/identity/verify/request/` return retryable `503 DELIVERY_FAILED` (no JWTs), while `/verify/resend/` logs the failure internally and returns uniform `202 Accepted`. User's unverified account shell remains inactive for login and can retry immediately on the next call.
4. **Concurrent Duplicate Registrations (Same Email or Phone):** `select_for_update()` + unique constraints on `UserIdentity.email` / `UserIdentity.phone` + savepoint `IntegrityError` catch ensure deterministic resolution (`409` or active pending challenge guidance) with zero HTTP `500` errors.
5. **Registration Closed Mid-Onboarding (`allow_new_registrations=False`):** Blocks new `/register/` signups and new Google account creation (`403`), while allowing existing pending unverified users to finish `/verify/resend/` and `/verify/`, and existing Google users to sign in.
6. **Google JWKS Transport Timeout vs Bad Token:** Network/HTTP cert lookup failures return `503 GOOGLE_VERIFICATION_TEMPORARILY_UNAVAILABLE`; invalid/expired/replayed tokens return `401`.
7. **Cache Outage During Nonce, Replay Guard, Dispatch Lock, or Rate Limit:** Fails closed (`503`), never silently skipping nonce consumption, token replay checks, dispatch mutual exclusion, or rate limiting.
7. **Cache Outage During Nonce, Replay Guard, Pre-Dispatch Lock Acquisition, or Rate Limit:** Fails closed (`503`), never silently skipping nonce consumption, token replay checks, dispatch mutual exclusion, or rate limiting. If cache/DB becomes transiently unavailable **after** dispatch strictly during `finally` lock release, log the failure safely (no OTP/`lock_owner`/PII secrets) and allow the short 30s lock TTL to expire safely.

---

## 14. Automated Test Plan

### Backend Unit, Security & Integration Tests (`accounts/tests/`)
1. **`test_phase2b_registration.py`:**
   - Commit-first ordering: simulate DB failure -> verify `send_mail`/`send_sms` and dispatch lock are NOT invoked.
   - Delivery failure after commit: challenge invalidated, 60s cooldown NOT set (immediate retry succeeds), ownership-safe lock released, unverified account remains blocked from password login, and next `/register/` reclaim or `/verify/resend/` succeeds.
   - Temporary dispatch lock contention across `/register/`, `/verify/resend/`, and `/identity/verify/request/`: lock held prevents second send, cache unavailable fails closed (`503`), expired lock owned by Worker B is NOT deleted by slow Worker A's `finally` cleanup (`lock_owner` mismatch preserved).
   - **Temporary Dispatch Lock & Atomic Ownership-Safe Release Suite (`test_phase2b_registration.py` & `DatabaseCache` / Redis mocks):**
     - Lock held prevents second concurrent send across `/register/`, `/verify/resend/`, and `/identity/verify/request/`; cache unavailable before dispatch fails closed (`503`).
     - **Explicit Lock-Release Safety Cases:**
       1. **Correct owner** releases its own lock cleanly.
       2. **Wrong owner** cannot release another worker's active lock (row/key remains intact).
       3. **Replaced lock:** A lock that expired and was re-acquired by Worker B is NOT deleted by slow Worker A's stale release call.
       4. **Missing or expired lock:** Handled cleanly as a safe no-op without raising unhandled exceptions.
       5. **Unavailable cache/DB on release:** Logged safely without exposing OTPs, passwords, or `lock_owner` secrets, without crashing request completion.
   - **Public `/api/auth/verify/resend/` Anti-Enumeration Suite:** assert identical `202 Accepted` status and JSON structure across (a) unknown target, (b) already-verified email/phone/Google account, (c) staff/superuser target, (d) eligible pending target with delivery success, (e) eligible pending target when delivery fails (`DELIVERY_FAILED` logged internally, NOT exposed), and (f) eligible pending target when `allow_new_registrations=False` (fresh OTP still dispatched).
   - `generate_unique_username()` collision recovery (`IntegrityError` retry) & legacy `username` login compatibility.
2. **`test_phase2b_otp_verification.py`:**
   - Anonymous `POST /api/auth/verify/` succeeds for initial unverified user (`200` + JWTs) and **rejects** challenges for users already having a verified contact or `google_sub`.
   - `POST /api/auth/identity/verify/request/` & `/confirm/` require auth (`401` if anonymous), enforce `challenge.user_id == request.user.id` (`403`/`400` on cross-user challenge), update `email_verified`/`phone_verified`, and **never** emit `access`/`refresh` tokens.
   - Attempt persistence across failures (`max_attempts=5`), expiration, cooldown-after-success, and `503` cache fail-closed behavior.
3. **`test_phase2b_google_oauth.py`:**
   - `POST /api/auth/google/challenge/` issues single-use flow/client-bound nonce; `flow="link"` requires auth; `Cache-Control: no-store`.
   - Valid ID token + valid nonce creates brand-new user (`unusable_password`, `201` + JWTs) when registrations enabled; rejected (`403`) when disabled.
   - Missing, expired, wrong-flow, wrong-client, wrong-user, or already-consumed nonce rejected (`401`).
   - Replayed `jti` / token digest rejected (`401`); cache unavailable during nonce or replay check fails closed (`503`).
   - **OIDC `aud` & `azp` Validation Suite:**
     - Single-audience token **without `azp`** succeeds (`200`/`201`).
     - Single-audience token with unapproved `azp` fails (`401`).
     - Multi-audience token with valid `azp` in allowed client IDs and aligned nonce `client_id` succeeds.
     - Multi-audience token missing `azp` OR with unapproved `azp` fails (`401`).
   - Invalid signature/exp (`401`) vs `TransportError` (`503`) distinction cleanly asserted.
   - Returning `google_sub` signs in (`200`), including when registrations are closed.
   - Existing local email match (both verified and unverified password accounts) -> **`409 ACCOUNT_LINK_REQUIRED`** (zero automatic linking).
   - Authenticated `POST /api/auth/google/link/` links cleanly (`200`, no JWTs), blocks linking another user's `google_sub` (`409`), blocks `is_staff`/`is_superuser`, and `/unlink/` blocks removing last credential.
4. **PostgreSQL Concurrency Tests (`accounts/tests/test_phase2b_pg_concurrency.py`):**
   - Uses `TransactionTestCase` + `ThreadPoolExecutor` with separate per-thread DB connections (`connections.close_all()` in worker setup/teardown).
   - **Environment Requirement:** Must execute against a real **PostgreSQL** database in staging/CI integration (`select_for_update()` true row-level locking). Tests skip gracefully on pure SQLite local runs and **SQLite runs never count as proof of PostgreSQL row-lock behavior**.
   - Scenarios covered:
     1. Two simultaneous `POST /api/auth/register/` requests with the same normalized email (single user created, no `500`, dispatch lock limits SMTP send to 1).
     2. Two simultaneous `POST /api/auth/register/` requests with the same normalized phone (single user created, no `500`, dispatch lock limits SMS send to 1).
     3. Concurrent `POST /api/auth/verify/resend/` and `POST /api/auth/identity/verify/request/` race -> post-commit dispatch lock prevents duplicate external OTP sends; lock ownership preserved under simulated delay.
     4. Concurrent abandoned-unverified account reclaim races.
     5. Concurrent `POST /api/auth/verify/` OTP verification & concurrent wrong-OTP attempt increment races.
     6. Concurrent `POST /api/auth/google/` & `POST /api/auth/google/link/` conflicts (`google_sub`/email uniqueness) + concurrent nonce/`jti` replay races.
     7. Database uniqueness & `IntegrityError` recovery without unhandled `500` responses.
     8. Post-rollback behavior verification (rolled-back registration triggers zero dispatches and leaves clean DB state).
     3. Concurrent `POST /api/auth/verify/resend/` and `POST /api/auth/identity/verify/request/` race -> post-commit dispatch lock prevents duplicate external OTP sends.
     4. Concurrent `DatabaseCache` lock-release & re-acquisition races on PostgreSQL (`SELECT ... FOR UPDATE` row locking): verify that concurrent release attempts (and a slow worker releasing an expired-and-replaced lock while a new worker acquires it) never delete a newly acquired lock belonging to another worker.
     5. Concurrent abandoned-unverified account reclaim races.
     6. Concurrent `POST /api/auth/verify/` OTP verification & concurrent wrong-OTP attempt increment races.
     7. Concurrent `POST /api/auth/google/` & `POST /api/auth/google/link/` conflicts (`google_sub`/email uniqueness) + concurrent nonce/`jti` replay races.
     8. Database uniqueness & `IntegrityError` recovery without unhandled `500` responses.
     9. Post-rollback behavior verification (rolled-back registration triggers zero dispatches and leaves clean DB state).

### Minimal Frontend Verification
- Vite build (`npm run build`) and ESLint pass cleanly with `api.js`, `AuthContext.jsx`, and minimal Google button wiring on `Login.jsx`.

---

## 15. Regression Test Plan

Run after every implementation milestone:
1. Full Phase 2A `accounts` suite (`login` with email/phone/username, unverified contact login block, `forgot-password`, `reset-password`, rate limits, `TenantScopingMiddleware`, `MeAPIView`).
2. Super Admin (`is_staff`/`is_superuser`) authentication & platform admin endpoints.
3. Phase 1 landing page routes and existing tenant workflows (`requires_shop_setup=False` for store owners).
4. `python manage.py check` and `python manage.py makemigrations --check --dry-run` (verifying zero unapplied/unexpected migrations).

---

## 16. Deployment & Production Readiness Checklist

- [x] Add `google-auth>=2.29.0` to `backend/requirements.txt` and verify local environment installation.
- [ ] Confirm migrations `0001`–`0004` applied (`python manage.py migrate --check`) and shared cache (`REDIS_URL` or PostgreSQL `DatabaseCache`) active in production (`DEBUG=False`).
- [ ] Configure `TRUSTED_PROXY_COUNT` accurately for Render / reverse proxy hops.
- [ ] Configure `GOOGLE_OAUTH_CLIENT_ID` (and `GOOGLE_OAUTH_ALLOWED_CLIENT_IDS`), Google Cloud Console Authorized JS Origins, `CORS_ALLOWED_ORIGINS`, and `Cross-Origin-Opener-Policy: same-origin-allow-popups` where GIS popup/One Tap is used.
- [ ] Configure production SMTP (`EMAIL_*`) with SPF/DKIM/DMARC.
- [ ] Keep `SMS_DELIVERY_PROVIDER` unset in production until external vendor-agnostic SMS adapter + India DLT compliance are ready (`channels.phone_otp=false`).
- [x] Implement and verify `python manage.py cleanup_expired_auth_challenges` (schedule execution in production cron/worker).
- [ ] Execute `accounts/tests/test_phase2b_pg_concurrency.py` against PostgreSQL before enabling `PlatformConfig.allow_new_registrations` in production.

---

## 17. Task-Wise Implementation Sequence & Effort Estimate

| Order | Task | Depends On | Est. Effort |
|---|---|---|---|
| **T1** | Update `challenges.py` (6-digit `VERIFY_CONTACT` OTP, strict split of initial vs secondary verification, ownership-safe post-commit dispatch lock, cooldown-after-delivery) & `notifications.py` (`dispatch_verification_challenge`, masking) | Phase 2A | 0.5 day |
| **T1** | Update `challenges.py` (6-digit `VERIFY_CONTACT` OTP, strict split of initial vs secondary verification, atomic ownership-safe dispatch lock via Redis Lua / `DatabaseCache` `SELECT ... FOR UPDATE`, cooldown-after-delivery) & `notifications.py` (`dispatch_verification_challenge`, masking) | Phase 2A | 0.5 day |
| **T2** | Update `identity.py` (collision-safe `generate_unique_username()` + shared `build_auth_session_payload()`) | Phase 2A | 0.25 day |
| **T3** | Implement `accounts/services/registration.py` (commit-first registration, `IntegrityError` race recovery, failed-delivery invalidation without cooldown, anti-enumeration `202` pending resend, secondary request with dispatch lock) | T1, T2 | 1.0 day |
| **T4** | Implement `accounts/services/google_oauth.py` (single-use flow/client-bound nonce, `jti` replay, OIDC `aud`/conditional `azp`, `401`/`503` classification, strict `409` no-auto-link, explicit link/unlink) + `requirements.txt` & `settings.py` | T2 | 1.25 days |
| **T5** | Add DRF serializers, views, URLs, `TenantScopingMiddleware.EXEMPT_PREFIXES`, and `cleanup_expired_auth_challenges` command | T3, T4 | 0.5 day |
| **T6** | Write backend unit, security, regression & **PostgreSQL concurrency tests** (`test_phase2b_pg_concurrency.py` + `TransactionTestCase`) | T5 | 1.25 days |
| **T7** | Minimal frontend authentication integration (`api.js` client methods, `AuthContext.jsx` auth helpers, minimal Google sign-in trigger on `Login.jsx`; **no** full `/register`/OTP/onboarding UI) | T5 | 0.5 day |
| **T8** | Verification pass (Phase 2A + 2B unit tests, PostgreSQL concurrency suite, `makemigrations --check --dry-run`, frontend build & lint) | T6, T7 | 0.5 day |

**Total Estimated Effort:** ~5.75 developer days.  
*(Full `/register` page, Email/Phone tabs, multi-step signup UX, dedicated OTP screen, and onboarding UX remain deferred to Phase 2D; Shop/Tenant provisioning and 14-day trial activation remain deferred to Phase 2C.)*

---

## 18. Acceptance Criteria for Phase 2B Completion

1. **Separated OTP Verification, Dispatch Locking, Anti-Enumeration & Commit-First Reliability:** Anonymous `/api/auth/verify/` activates only initial unverified accounts and rejects any challenge belonging to an already-verified/linked account. Authenticated `/api/auth/identity/verify/request/` and `/confirm/` enforce `challenge.user_id == request.user.id` and never emit JWTs. Registration/resend/secondary-request enforce commit-first DB completion followed by an ownership-protected shared-cache dispatch lock (failing closed `503` on cache outage), invalidate challenges and skip 60s cooldown on failed delivery, allow existing pending users to finish verification when `allow_new_registrations=False`, and return identical `202 Accepted` anti-enumeration responses on public `/api/auth/verify/resend/`.
1. **Separated OTP Verification, Atomic Dispatch Locking, Anti-Enumeration & Commit-First Reliability:** Anonymous `/api/auth/verify/` activates only initial unverified accounts and rejects any challenge belonging to an already-verified/linked account. Authenticated `/api/auth/identity/verify/request/` and `/confirm/` enforce `challenge.user_id == request.user.id` and never emit JWTs. Registration/resend/secondary-request enforce commit-first DB completion followed by an atomic ownership-protected shared-cache dispatch lock (Redis Lua CAS-delete or `DatabaseCache` `transaction.atomic()` + `SELECT ... FOR UPDATE` on `django_shared_cache`; failing closed `503` if cache unavailable pre-dispatch), invalidate challenges and skip 60s cooldown on failed delivery, allow existing pending users to finish verification when `allow_new_registrations=False`, and return identical `202 Accepted` anti-enumeration responses on public `/api/auth/verify/resend/`.
2. **Hardened Google OAuth & Explicit Linking Only:** `/api/auth/google/challenge/` and `/api/auth/google/` enforce single-use flow/client-bound `nonce`, atomic `jti` replay protection in shared cache, GIS XHR/CORS/nonce CSRF protections, OIDC-compliant `aud` + conditional `azp` validation (accepting valid single-audience tokens without `azp`, requiring/validating `azp` on multi-audience tokens and whenever `azp` is present), `401` vs `503` error classification, returning `google_sub` sign-in, strict `409 ACCOUNT_LINK_REQUIRED` on any local email match (no auto-link), explicit authenticated `/api/auth/google/link/`, and full `is_staff`/`is_superuser` isolation.
3. **Phase Boundary & Migration Cleanliness:** Only minimal frontend authentication integration (`api.js`, `AuthContext.jsx`, minimal Google sign-in trigger on `Login.jsx`) is included; full `/register`/OTP/onboarding UI stays in Phase 2D and Shop/trial provisioning stays in Phase 2C. Zero conflicting schema migrations added (`0001`–`0004` preserved; any unforeseen migration >= `0005`).
4. **PostgreSQL Concurrency & Zero Regressions:** `test_phase2b_pg_concurrency.py` passes against real PostgreSQL covering simultaneous email/phone registrations, dispatch lock duplicate prevention, abandoned reclaim races, concurrent OTP verification, concurrent Google linking/replay races, and rollback invariants, alongside all Phase 2A regression tests and frontend build/lint checks.
4. **PostgreSQL Concurrency & Zero Regressions:** `test_phase2b_pg_concurrency.py` passes against real PostgreSQL covering simultaneous email/phone registrations, dispatch lock contention and `SELECT ... FOR UPDATE` release safety (correct owner, wrong owner, replaced lock, missing/expired lock, concurrent release vs acquisition), abandoned reclaim races, concurrent OTP verification, concurrent Google linking/replay races, and rollback invariants, alongside all Phase 2A regression tests and frontend build/lint checks.

---

## 19. Implementation Status (Updated 2026-12-06)

- **Backend & Frontend Phase 2B Implementation:** Completed across `challenges.py`, `notifications.py`, `identity.py`, `registration.py`, `google_oauth.py`, serializers, views, URLs, `cleanup_expired_auth_challenges.py`, `api.js`, `AuthContext.jsx`, `GoogleSignInButton.jsx`, `Login.jsx`, `Register.jsx`, and `Settings.jsx` (extended further into Phase 2C onboarding in `ShopSetupWizard.jsx`).
- **Verified Locally:** `accounts/tests_phase2b.py` + full Django suite (`67` tests passing), `manage.py check`, `manage.py makemigrations --check --dry-run`, isolated live MongoDB E2E script (`scripts/verify_e2e_isolated.py`), ESLint, and Vite build.
- **Staging/Production Note:** Real PostgreSQL row-lock concurrency suite (`test_phase2b_pg_concurrency.py`) and live Google Cloud / SMTP secrets remain staging/production environment verification items since this local workstation runs SQLite + MongoDB without production credentials.
