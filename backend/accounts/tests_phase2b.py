import base64
import re
import socketserver
import threading
from datetime import timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from google.auth.exceptions import TransportError
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from accounts.models import AuthChallengeToken, UserIdentity
from accounts.services.challenges import (
    acquire_otp_dispatch_lock,
    hash_challenge_secret,
    release_otp_dispatch_lock,
)
from accounts.services.identity import generate_unique_username

User = get_user_model()


class DummySmsProvider:
    sent = []
    name = "dummy_sms"

    @classmethod
    def send_sms(cls, *, phone_number: str, message: str) -> bool:
        cls.sent.append({"phone_number": phone_number, "message": message})
        return True


class Phase2BRegistrationAndOtpTests(APITestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        DummySmsProvider.sent.clear()
        self.client = APIClient()

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        GOOGLE_OAUTH_CLIENT_ID="test-client-id.apps.googleusercontent.com",
    )
    @patch("accounts.services.registration.is_public_registration_enabled", return_value=True)
    @patch("accounts.views.is_public_registration_enabled", return_value=True)
    def test_onboarding_config_and_email_register_verify_flow(self, _m1, _m2):
        cfg_resp = self.client.get("/api/auth/onboarding/config/")
        self.assertEqual(cfg_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(cfg_resp.data["registration_enabled"])
        self.assertTrue(cfg_resp.data["channels"]["email_otp"])
        self.assertTrue(cfg_resp.data["channels"]["google_oauth"])
        self.assertEqual(cfg_resp.data["otp_length"], 6)

        with patch("accounts.services.registration.record_platform_audit"), patch(
            "accounts.views.record_platform_audit"
        ), patch("accounts.services.identity.StoreMembership.objects", return_value=[]):
            reg_resp = self.client.post(
                "/api/auth/register/",
                {
                    "channel": "EMAIL",
                    "email": "Owner@Kanakku.in",
                    "password": "StrongPassword#2026",
                    "full_name": "Aravind Kumar",
                },
                format="json",
            )
            self.assertEqual(reg_resp.status_code, status.HTTP_202_ACCEPTED)
            self.assertTrue(reg_resp.data["verification_required"])
            self.assertNotIn("access", reg_resp.data)
            self.assertEqual(len(mail.outbox), 1)

            # Extract 6-digit OTP from email body
            body = mail.outbox[0].body
            otp = next(tok for tok in body.split() if len(tok) == 6 and tok.isdigit())

            # Unverified user cannot log in yet
            login_blocked = self.client.post(
                "/api/auth/login/",
                {"username": "owner@kanakku.in", "password": "StrongPassword#2026"},
                format="json",
            )
            self.assertEqual(login_blocked.status_code, status.HTTP_401_UNAUTHORIZED)

            # Wrong OTP increments attempts persistently
            bad_verify = self.client.post(
                "/api/auth/verify/",
                {"channel": "EMAIL", "target": "owner@kanakku.in", "otp": "000000"},
                format="json",
            )
            self.assertEqual(bad_verify.status_code, status.HTTP_400_BAD_REQUEST)
            chg = AuthChallengeToken.objects.get(target="owner@kanakku.in")
            self.assertEqual(chg.attempts, 1)

            # Valid OTP activates account and returns JWTs with requires_shop_setup=True
            ok_verify = self.client.post(
                "/api/auth/verify/",
                {"channel": "EMAIL", "target": "owner@kanakku.in", "otp": otp},
                format="json",
            )
            self.assertEqual(ok_verify.status_code, status.HTTP_200_OK)
            self.assertIn("access", ok_verify.data)
            self.assertTrue(ok_verify.data["user"]["email_verified"])
            self.assertTrue(ok_verify.data["user"]["requires_shop_setup"])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    )
    @patch("accounts.services.registration.is_public_registration_enabled", return_value=True)
    def test_delivery_failure_invalidates_challenge_and_skips_cooldown(self, _mock_enabled):
        with patch(
            "accounts.services.registration.dispatch_verification_challenge",
            return_value=SimpleNamespace(
                channel="EMAIL", configured=True, delivered=False, provider="smtp", detail="down"
            ),
        ):
            fail_resp = self.client.post(
                "/api/auth/register/",
                {
                    "channel": "EMAIL",
                    "email": "retry@kanakku.in",
                    "password": "StrongPassword#2026",
                    "full_name": "Retry Owner",
                },
                format="json",
            )
            self.assertEqual(fail_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
            self.assertEqual(fail_resp.data["code"], "DELIVERY_FAILED")
            # Failed challenge is consumed immediately
            chg = AuthChallengeToken.objects.filter(target="retry@kanakku.in").first()
            self.assertIsNotNone(chg.consumed_at)

        # Immediate retry succeeds even when registrations subsequently close (abandoned shell reclaim)
        with patch("accounts.services.registration.is_public_registration_enabled", return_value=False), patch(
            "accounts.services.registration.StoreMembership.objects",
            return_value=SimpleNamespace(first=lambda: None),
        ), patch(
            "accounts.services.registration.record_platform_audit"
        ):
            retry_resp = self.client.post(
                "/api/auth/register/",
                {
                    "channel": "EMAIL",
                    "email": "retry@kanakku.in",
                    "password": "StrongPassword#2026",
                    "full_name": "Retry Owner",
                },
                format="json",
            )
            self.assertEqual(retry_resp.status_code, status.HTTP_202_ACCEPTED)
            self.assertEqual(len(mail.outbox), 1)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        SMS_DELIVERY_PROVIDER=DummySmsProvider,
    )
    def test_anti_enumeration_resend_and_secondary_verification_isolation(self):
        verified_user = User.objects.create_user(
            username=generate_unique_username(),
            email="verified@kanakku.in",
            password="StrongPassword#2026",
        )
        UserIdentity.objects.create(
            user=verified_user, email="verified@kanakku.in", email_verified=True
        )
        other_user = User.objects.create_user(
            username=generate_unique_username(),
            email="other@kanakku.in",
            password="StrongPassword#2026",
        )
        UserIdentity.objects.create(
            user=other_user, email="other@kanakku.in", email_verified=True
        )

        # Anti-enumeration: unknown vs already-verified return identical 202 payload shape
        r1 = self.client.post(
            "/api/auth/verify/resend/",
            {"channel": "EMAIL", "target": "unknown_user@kanakku.in"},
            format="json",
        )
        r2 = self.client.post(
            "/api/auth/verify/resend/",
            {"channel": "EMAIL", "target": "verified@kanakku.in"},
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(r2.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(set(r1.data.keys()), set(r2.data.keys()))
        self.assertEqual(len(mail.outbox), 0)

        # Secondary verification requires auth & binds challenge to request.user
        anon_sec = self.client.post(
            "/api/auth/identity/verify/request/",
            {"channel": "PHONE", "target": "9876543210"},
            format="json",
        )
        self.assertEqual(anon_sec.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=verified_user)
        sec_req = self.client.post(
            "/api/auth/identity/verify/request/",
            {"channel": "PHONE", "target": "9876543210"},
            format="json",
        )
        self.assertEqual(sec_req.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(len(DummySmsProvider.sent), 1)
        otp = re.search(r"\b(\d{6})\b", DummySmsProvider.sent[0]["message"]).group(1)

        # Secondary OTP CANNOT be redeemed on public /api/auth/verify/
        anon_client = APIClient()
        exploit_attempt = anon_client.post(
            "/api/auth/verify/",
            {"channel": "PHONE", "target": "9876543210", "otp": otp},
            format="json",
        )
        self.assertEqual(exploit_attempt.status_code, status.HTTP_400_BAD_REQUEST)

        # Cross-user confirm is rejected (403)
        other_client = APIClient()
        other_client.force_authenticate(user=other_user)
        cross_user = other_client.post(
            "/api/auth/identity/verify/confirm/",
            {"channel": "PHONE", "target": "9876543210", "otp": otp},
            format="json",
        )
        self.assertEqual(cross_user.status_code, status.HTTP_403_FORBIDDEN)

        # Owner confirms cleanly without minting JWTs
        ok_sec = self.client.post(
            "/api/auth/identity/verify/confirm/",
            {"channel": "PHONE", "target": "9876543210", "otp": otp},
            format="json",
        )
        self.assertEqual(ok_sec.status_code, status.HTTP_200_OK)
        self.assertTrue(ok_sec.data["verified"])
        self.assertNotIn("access", ok_sec.data)
        self.assertTrue(ok_sec.data["identity"]["phone_verified"])

    def test_dispatch_lock_ownership_safety_and_cleanup_command(self):
        owner_a = acquire_otp_dispatch_lock("EMAIL", "locktest@kanakku.in")
        self.assertFalse(release_otp_dispatch_lock("EMAIL", "locktest@kanakku.in", "wrong-owner"))
        self.assertTrue(release_otp_dispatch_lock("EMAIL", "locktest@kanakku.in", owner_a))
        self.assertFalse(release_otp_dispatch_lock("EMAIL", "locktest@kanakku.in", owner_a))

        u = User.objects.create_user(username="cleanup_usr", password="StrongPassword#2026")
        AuthChallengeToken.objects.create(
            user=u,
            channel="EMAIL",
            purpose="VERIFY_CONTACT",
            target="old@kanakku.in",
            token_hash=hash_challenge_secret("123456"),
            expires_at=timezone.now() - timezone.timedelta(days=10),
        )
        out = StringIO()
        call_command("cleanup_expired_auth_challenges", days=7, stdout=out)
        self.assertIn("Deleted 1", out.getvalue())


class Phase2BGoogleOAuthTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client_id = "test-google-client.apps.googleusercontent.com"

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client.apps.googleusercontent.com")
    def test_google_nonce_oidc_aud_azp_no_autolink_and_explicit_link(self):
        # 1. Issue login nonce
        ch_resp = self.client.post("/api/auth/google/challenge/", {"flow": "login"}, format="json")
        self.assertEqual(ch_resp.status_code, status.HTTP_200_OK)
        nonce = ch_resp.data["nonce"]

        # 2. Brand-new Google user created when registrations enabled
        claims = {
            "iss": "https://accounts.google.com",
            "aud": self.client_id,
            "sub": "google-sub-1001",
            "email": "NewGoogle@Kanakku.in",
            "email_verified": True,
            "name": "Meera Textiles",
            "nonce": nonce,
            "jti": "jti-1001",
            "exp": int(timezone.now().timestamp()) + 300,
        }
        with patch("accounts.services.google_oauth.google_id_token.verify_oauth2_token", return_value=claims), patch(
            "accounts.services.google_oauth.is_public_registration_enabled", return_value=True
        ), patch("accounts.services.google_oauth.record_platform_audit"), patch(
            "accounts.services.identity.StoreMembership.objects", return_value=[]
        ):
            ok_resp = self.client.post(
                "/api/auth/google/", {"id_token": "mock-token-1"}, format="json"
            )
            self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
            self.assertTrue(ok_resp.data["is_new_user"])
            self.assertTrue(ok_resp.data["user"]["google_linked"])

            # Replay of same nonce/token is rejected
            replay_resp = self.client.post(
                "/api/auth/google/", {"id_token": "mock-token-1"}, format="json"
            )
            self.assertEqual(replay_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # 3. Existing local email match MUST return 409 ACCOUNT_LINK_REQUIRED (no auto-link)
        local_user = User.objects.create_user(
            username=generate_unique_username(),
            email="existing@kanakku.in",
            password="StrongPassword#2026",
        )
        UserIdentity.objects.create(user=local_user, email="existing@kanakku.in", email_verified=True)

        ch2 = self.client.post("/api/auth/google/challenge/", {"flow": "login"}, format="json")
        claims_existing = {
            "iss": "https://accounts.google.com",
            "aud": self.client_id,
            "sub": "google-sub-2002",
            "email": "existing@kanakku.in",
            "email_verified": True,
            "nonce": ch2.data["nonce"],
            "jti": "jti-2002",
            "exp": int(timezone.now().timestamp()) + 300,
        }
        with patch("accounts.services.google_oauth.google_id_token.verify_oauth2_token", return_value=claims_existing):
            conflict_resp = self.client.post(
                "/api/auth/google/", {"id_token": "mock-token-2"}, format="json"
            )
            self.assertEqual(conflict_resp.status_code, status.HTTP_409_CONFLICT)
            self.assertEqual(conflict_resp.data["code"], "ACCOUNT_LINK_REQUIRED")

        # 4. Explicit authenticated link succeeds, and unlink works since local_user has password + verified email
        self.client.force_authenticate(user=local_user)
        ch_link = self.client.post("/api/auth/google/challenge/", {"flow": "link"}, format="json")
        self.assertEqual(ch_link.status_code, status.HTTP_200_OK)
        claims_link = {
            **claims_existing,
            "nonce": ch_link.data["nonce"],
            "jti": "jti-link-2002",
        }
        with patch("accounts.services.google_oauth.google_id_token.verify_oauth2_token", return_value=claims_link), patch(
            "accounts.services.google_oauth.record_platform_audit"
        ):
            link_resp = self.client.post(
                "/api/auth/google/link/", {"id_token": "mock-token-link"}, format="json"
            )
            self.assertEqual(link_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(link_resp.data["linked"])

            unlink_resp = self.client.post("/api/auth/google/unlink/", {}, format="json")
            self.assertEqual(unlink_resp.status_code, status.HTTP_200_OK)
            self.assertFalse(unlink_resp.data["linked"])

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client.apps.googleusercontent.com")
    def test_google_transport_error_returns_503(self):
        ch = self.client.post("/api/auth/google/challenge/", {"flow": "login"}, format="json")
        with patch(
            "accounts.services.google_oauth.google_id_token.verify_oauth2_token",
            side_effect=TransportError("JWKS fetch failed"),
        ):
            resp = self.client.post(
                "/api/auth/google/",
                {"id_token": "some-token", "nonce": ch.data["nonce"]},
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)


class HealthAndPermissionTests(APITestCase):
    def test_liveness_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "ok")

    def test_readiness_check_returns_503_when_mongo_unreachable(self):
        with patch("accounts.views_support.get_db", side_effect=RuntimeError("mongo down")):
            resp = self.client.get("/api/health/ready/")
            self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
            self.assertEqual(resp.data["status"], "degraded")


class _SmtpSessionHandler(socketserver.StreamRequestHandler):
    def handle(self):
        server = self.server
        self.wfile.write(b"220 kanakku-test.local ESMTP Ready\r\n")
        authenticated = False
        mail_from = ""
        rcpt_to = []
        while True:
            line = self.rfile.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="replace").rstrip("\r\n")
            upper = text.upper()
            if upper.startswith("EHLO") or upper.startswith("HELO"):
                self.wfile.write(b"250-kanakku-test.local\r\n250 AUTH PLAIN LOGIN\r\n")
            elif upper.startswith("AUTH PLAIN"):
                parts = text.split(" ", 2)
                if len(parts) == 3:
                    raw = base64.b64decode(parts[2]).decode("utf-8", errors="replace").split("\x00")
                    if len(raw) >= 3 and raw[1] == server.username and raw[2] == server.password:
                        authenticated = True
                        self.wfile.write(b"235 2.7.0 Authentication successful\r\n")
                    else:
                        self.wfile.write(b"535 5.7.8 Authentication credentials invalid\r\n")
                else:
                    self.wfile.write(b"334 \r\n")
                    cred = self.rfile.readline().decode("utf-8", errors="replace").strip()
                    raw = base64.b64decode(cred).decode("utf-8", errors="replace").split("\x00")
                    if len(raw) >= 3 and raw[1] == server.username and raw[2] == server.password:
                        authenticated = True
                        self.wfile.write(b"235 2.7.0 Authentication successful\r\n")
                    else:
                        self.wfile.write(b"535 5.7.8 Authentication credentials invalid\r\n")
            elif upper.startswith("MAIL FROM:"):
                if not authenticated:
                    self.wfile.write(b"530 Authentication required\r\n")
                else:
                    mail_from = text.split(":", 1)[1].strip()
                    rcpt_to = []
                    self.wfile.write(b"250 2.1.0 OK\r\n")
            elif upper.startswith("RCPT TO:"):
                rcpt_to.append(text.split(":", 1)[1].strip())
                self.wfile.write(b"250 2.1.5 OK\r\n")
            elif upper == "DATA":
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                data_lines = []
                while True:
                    dline = self.rfile.readline()
                    if not dline or dline in (b".\r\n", b".\n"):
                        break
                    data_lines.append(dline.decode("utf-8", errors="replace"))
                server.messages.append(
                    {"mail_from": mail_from, "rcpt_to": rcpt_to, "raw": "".join(data_lines)}
                )
                self.wfile.write(b"250 2.0.0 OK queued\r\n")
            elif upper == "QUIT":
                self.wfile.write(b"221 Bye\r\n")
                break
            else:
                self.wfile.write(b"250 OK\r\n")


class _LocalSmtpServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, username: str, password: str):
        super().__init__(("127.0.0.1", 0), _SmtpSessionHandler)
        self.username = username
        self.password = password
        self.messages = []


class SmtpRegistrationHardeningTests(APITestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()

    def test_unconfigured_smtp_returns_503_and_conflicting_tls_ssl_rejected(self):
        from accounts.services.notifications import is_email_delivery_configured

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="smtp.gmail.com",
            EMAIL_PORT=587,
            EMAIL_USE_TLS=True,
            EMAIL_USE_SSL=False,
            EMAIL_HOST_USER="",
            EMAIL_HOST_PASSWORD="",
            EMAIL_ALLOW_UNAUTHENTICATED_SMTP=False,
        ):
            self.assertFalse(is_email_delivery_configured())
            with patch("accounts.views.is_public_registration_enabled", return_value=False):
                cfg = self.client.get("/api/auth/onboarding/config/")
                self.assertEqual(cfg.status_code, status.HTTP_200_OK)
                self.assertFalse(cfg.data["registration_enabled"])
                self.assertFalse(cfg.data["channels"]["email_otp"])

            resp = self.client.post(
                "/api/auth/register/",
                {
                    "channel": "EMAIL",
                    "email": "testowner@kanakku.in",
                    "password": "StrongPassword#2026",
                    "full_name": "Test Owner",
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
            self.assertEqual(resp.data["code"], "DELIVERY_UNAVAILABLE")

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="smtp.gmail.com",
            EMAIL_PORT=587,
            EMAIL_USE_TLS=True,
            EMAIL_USE_SSL=True,
            EMAIL_HOST_USER="mailer@kanakku.in",
            EMAIL_HOST_PASSWORD="app-password",
        ):
            self.assertFalse(is_email_delivery_configured())

    def test_real_smtp_registration_duplicate_invalid_expired_otp_and_rate_limit(self):
        smtp = _LocalSmtpServer(username="mailer@kanakku.in", password="smtp-test-password")
        thread = threading.Thread(target=smtp.serve_forever, daemon=True)
        thread.start()
        port = smtp.server_address[1]
        try:
            with override_settings(
                EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
                EMAIL_HOST="127.0.0.1",
                EMAIL_PORT=port,
                EMAIL_USE_TLS=False,
                EMAIL_USE_SSL=False,
                EMAIL_HOST_USER="mailer@kanakku.in",
                EMAIL_HOST_PASSWORD="smtp-test-password",
                DEFAULT_FROM_EMAIL="Kanakku <mailer@kanakku.in>",
                TRUSTED_PROXY_COUNT=1,
            ), patch("accounts.services.registration.is_public_registration_enabled", return_value=True), patch(
                "accounts.views.is_public_registration_enabled", return_value=True
            ), patch("accounts.services.registration.record_platform_audit"), patch(
                "accounts.views.record_platform_audit"
            ), patch("accounts.services.identity.StoreMembership.objects", return_value=[]):
                # 1. Verify SMTP command succeeds cleanly without exposing credentials
                cmd_out = StringIO()
                call_command("verify_smtp", "--connect", stdout=cmd_out)
                self.assertIn('"reachable": true', cmd_out.getvalue())
                self.assertNotIn("smtp-test-password", cmd_out.getvalue())

                # 2. Register over real SMTP backend
                reg = self.client.post(
                    "/api/auth/register/",
                    {
                        "channel": "EMAIL",
                        "email": "RealSmtp@Kanakku.in",
                        "password": "StrongPassword#2026",
                        "full_name": "Smtp Owner",
                    },
                    HTTP_X_FORWARDED_FOR="203.0.113.10",
                    format="json",
                )
                self.assertEqual(reg.status_code, status.HTTP_202_ACCEPTED)
                self.assertEqual(len(smtp.messages), 1)
                otp_match = re.search(r"\b(\d{6})\b", smtp.messages[0]["raw"])
                self.assertIsNotNone(otp_match)
                otp = otp_match.group(1)

                # 3. Expired OTP is rejected with 400
                chg = AuthChallengeToken.objects.get(target="realsmtp@kanakku.in")
                AuthChallengeToken.objects.filter(pk=chg.pk).update(
                    expires_at=timezone.now() - timedelta(minutes=1)
                )
                exp_resp = self.client.post(
                    "/api/auth/verify/",
                    {"channel": "EMAIL", "target": "realsmtp@kanakku.in", "otp": otp},
                    format="json",
                )
                self.assertEqual(exp_resp.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(exp_resp.data["code"], "INVALID_OR_EXPIRED_OTP")

                # Restore expiry to test wrong OTP attempt tracking, exhaustion, and valid verification
                AuthChallengeToken.objects.filter(pk=chg.pk).update(
                    expires_at=timezone.now() + timedelta(minutes=10)
                )
                bad_resp = self.client.post(
                    "/api/auth/verify/",
                    {"channel": "EMAIL", "target": "realsmtp@kanakku.in", "otp": "999999"},
                    format="json",
                )
                self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
                chg.refresh_from_db()
                self.assertEqual(chg.attempts, 1)

                # Valid OTP activates account cleanly
                ok_resp = self.client.post(
                    "/api/auth/verify/",
                    {"channel": "EMAIL", "target": "realsmtp@kanakku.in", "otp": otp},
                    format="json",
                )
                self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
                self.assertIn("access", ok_resp.data)

                # 4. Duplicate email returns 409 ACCOUNT_ALREADY_EXISTS
                dup_resp = self.client.post(
                    "/api/auth/register/",
                    {
                        "channel": "EMAIL",
                        "email": "realsmtp@kanakku.in",
                        "password": "AnotherPassword#2026",
                        "full_name": "Duplicate Owner",
                    },
                    HTTP_X_FORWARDED_FOR="203.0.113.11",
                    format="json",
                )
                self.assertEqual(dup_resp.status_code, status.HTTP_409_CONFLICT)
                self.assertEqual(dup_resp.data["code"], "ACCOUNT_ALREADY_EXISTS")

                # 5. Per-target rate limit triggers 429 RATE_LIMIT_EXCEEDED after 5 attempts
                for idx in range(4):
                    self.client.post(
                        "/api/auth/register/",
                        {
                            "channel": "EMAIL",
                            "email": "realsmtp@kanakku.in",
                            "password": "AnotherPassword#2026",
                            "full_name": "Rate Test",
                        },
                        HTTP_X_FORWARDED_FOR=f"203.0.113.{20 + idx}",
                        format="json",
                    )
                rl_resp = self.client.post(
                    "/api/auth/register/",
                    {
                        "channel": "EMAIL",
                        "email": "realsmtp@kanakku.in",
                        "password": "AnotherPassword#2026",
                        "full_name": "Rate Test",
                    },
                    HTTP_X_FORWARDED_FOR="203.0.113.99",
                    format="json",
                )
                self.assertEqual(rl_resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
                self.assertEqual(rl_resp.data["code"], "RATE_LIMIT_EXCEEDED")
        finally:
            smtp.shutdown()
            smtp.server_close()

    @override_settings(
        CACHES={
            "default": {
                "BACKEND": "django.core.cache.backends.db.DatabaseCache",
                "LOCATION": "django_shared_cache",
            }
        }
    )
    def test_database_cache_dispatch_lock_acquire_and_release(self):
        cache.clear()
        owner = acquire_otp_dispatch_lock("EMAIL", "dbcache@kanakku.in")
        self.assertFalse(release_otp_dispatch_lock("EMAIL", "dbcache@kanakku.in", "wrong-owner"))
        self.assertTrue(release_otp_dispatch_lock("EMAIL", "dbcache@kanakku.in", owner))
        # Re-acquisition immediately succeeds once released cleanly
        owner2 = acquire_otp_dispatch_lock("EMAIL", "dbcache@kanakku.in")
        self.assertTrue(release_otp_dispatch_lock("EMAIL", "dbcache@kanakku.in", owner2))

    def test_console_email_backend_accepted_in_debug_dev_only(self):
        from accounts.services.notifications import is_email_delivery_configured

        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            EMAIL_HOST_USER="",
            EMAIL_HOST_PASSWORD="",
        ):
            self.assertFalse(is_email_delivery_configured())

        with override_settings(
            DEBUG=True,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            EMAIL_HOST_USER="",
            EMAIL_HOST_PASSWORD="",
        ), patch("accounts.services.registration.is_public_registration_enabled", return_value=True), patch(
            "accounts.views.is_public_registration_enabled", return_value=True
        ), patch("accounts.services.registration.record_platform_audit"), patch(
            "accounts.views.record_platform_audit"
        ), patch("accounts.services.identity.StoreMembership.objects", return_value=[]):
            self.assertTrue(is_email_delivery_configured())
            cfg = self.client.get("/api/auth/onboarding/config/")
            self.assertEqual(cfg.status_code, status.HTTP_200_OK)
            self.assertTrue(cfg.data["channels"]["email_otp"])
            reg = self.client.post(
                "/api/auth/register/",
                {
                    "channel": "EMAIL",
                    "email": "consoledev@kanakku.in",
                    "password": "StrongPassword#2026",
                    "full_name": "Console Dev",
                },
                format="json",
            )
            self.assertEqual(reg.status_code, status.HTTP_202_ACCEPTED)
            self.assertTrue(reg.data["verification_required"])
