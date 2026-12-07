from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from bson import ObjectId
from django.core import mail
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from pymongo.errors import ServerSelectionTimeoutError
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from accounts.models import AuthChallengeToken, UserIdentity
from accounts.services.challenges import (
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    enforce_rate_limit,
    get_request_ip,
    hash_challenge_secret,
)
from accounts.services.identity import normalize_email, normalize_phone

User = get_user_model()


class DummySmsProvider:
    sent_messages = []
    name = "dummy_test_sms"

    @classmethod
    def send_sms(cls, *, phone_number: str, message: str) -> bool:
        cls.sent_messages.append({"phone_number": phone_number, "message": message})
        return True


class IdentityAndMultiLoginTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _mock_store_setup(self, mock_membership_cls, mock_store_cls, user, stores_spec):
        memberships = []
        stores_by_id = {}
        for spec in stores_spec:
            sid = str(spec["id"])
            memberships.append(
                SimpleNamespace(user_id=str(user.id), store_id=sid, role=spec["role"], is_active=True)
            )
            stores_by_id[sid] = SimpleNamespace(
                id=spec["id"],
                name=spec["name"],
                slug=spec["slug"],
                status=spec.get("status", "ACTIVE"),
            )
        mock_membership_cls.objects.return_value = memberships
        mock_store_cls.objects.side_effect = (
            lambda **kwargs: SimpleNamespace(
                first=lambda sid=str(kwargs.get("id")): stores_by_id.get(sid)
            )
        )

    @patch("accounts.services.identity.Store")
    @patch("accounts.services.identity.StoreMembership")
    def test_legacy_username_login_and_jwt_multi_store_claims(
        self, mock_membership_cls, mock_store_cls
    ):
        owner = User.objects.create_user(
            username="legacy_owner",
            email="legacy@shop.com",
            password="LegacyPassword!123",
        )
        store_1 = ObjectId()
        store_2 = ObjectId()
        self._mock_store_setup(
            mock_membership_cls,
            mock_store_cls,
            owner,
            [
                {"id": store_1, "name": "Silk House", "slug": "silk-house", "role": "OWNER"},
                {"id": store_2, "name": "Cotton Mart", "slug": "cotton-mart", "role": "MANAGER"},
            ],
        )

        resp = self.client.post(
            "/api/auth/login/",
            {"username": "legacy_owner", "password": "LegacyPassword!123"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["user"]["username"], "legacy_owner")
        self.assertEqual(resp.data["user"]["active_store_id"], str(store_1))
        self.assertEqual(resp.data["user"]["role"], "OWNER")
        self.assertEqual(len(resp.data["user"]["stores"]), 2)
        self.assertTrue(resp.data["user"]["has_store"])
        self.assertFalse(resp.data["user"]["requires_shop_setup"])

        claims = jwt.decode(resp.data["access"], options={"verify_signature": False})
        self.assertEqual(claims["active_store_id"], str(store_1))
        self.assertEqual(claims["role"], "OWNER")
        self.assertEqual(len(claims["stores"]), 2)

    @patch("accounts.services.identity.StoreMembership.objects", return_value=[])
    def test_verified_email_and_phone_login_with_normalization(self, _mock_memberships):
        self.assertEqual(normalize_email("  Owner@Example.COM "), "owner@example.com")
        self.assertEqual(normalize_phone(" 098765-43210 "), "+919876543210")
        self.assertEqual(normalize_phone("+91 98765 43210"), "+919876543210")
        with self.assertRaises(ValueError):
            normalize_phone("invalid-phone")

        user = User.objects.create_user(
            username="usr_a1b2c3",
            email="Owner@Example.com",
            password="StrongUserPass!987",
        )
        UserIdentity.objects.create(
            user=user,
            email="  OWNER@EXAMPLE.COM ",
            email_verified=True,
            phone=" 98765 43210 ",
            phone_verified=True,
        )

        # Login with normalized email
        email_resp = self.client.post(
            "/api/auth/login/",
            {"email": "  owner@example.com ", "password": "StrongUserPass!987"},
            format="json",
        )
        self.assertEqual(email_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(email_resp.data["user"]["username"], "usr_a1b2c3")
        self.assertTrue(email_resp.data["user"]["email_verified"])
        self.assertEqual(email_resp.data["user"]["phone"], "+919876543210")

        # Login with local 10-digit phone or E.164 via identifier / phone field
        for payload in (
            {"phone": "+91 98765 43210", "password": "StrongUserPass!987"},
            {"username": "9876543210", "password": "StrongUserPass!987"},
            {"identifier": "09876543210", "password": "StrongUserPass!987"},
        ):
            phone_resp = self.client.post("/api/auth/login/", payload, format="json")
            self.assertEqual(phone_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(phone_resp.data["user"]["id"], user.id)

        # Invalid password rejected cleanly
        bad_resp = self.client.post(
            "/api/auth/login/",
            {"phone": "+919876543210", "password": "WrongPassword!987"},
            format="json",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_verification_status_enforced_for_email_and_phone_login(self):
        user = User.objects.create_user(
            username="usr_pending",
            email="pending@shop.com",
            password="StrongUserPass!987",
        )
        UserIdentity.objects.create(
            user=user,
            email="pending@shop.com",
            email_verified=False,
            phone="+919811122233",
            phone_verified=False,
        )

        # Incorrect password for unverified email/phone must return generic error (no enumeration)
        bad_email = self.client.post(
            "/api/auth/login/",
            {"email": "pending@shop.com", "password": "WrongPassword!999"},
            format="json",
        )
        self.assertEqual(bad_email.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn("not verified", str(bad_email.data["detail"]).lower())
        self.assertIn("no active account", str(bad_email.data["detail"]).lower())

        bad_phone = self.client.post(
            "/api/auth/login/",
            {"phone": "9811122233", "password": "WrongPassword!999"},
            format="json",
        )
        self.assertEqual(bad_phone.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn("not verified", str(bad_phone.data["detail"]).lower())
        self.assertIn("no active account", str(bad_phone.data["detail"]).lower())

        # Correct password for unverified email/phone reveals verification requirement
        resp_email = self.client.post(
            "/api/auth/login/",
            {"email": "pending@shop.com", "password": "StrongUserPass!987"},
            format="json",
        )
        self.assertEqual(resp_email.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("not verified", str(resp_email.data["detail"]).lower())

        resp_ident = self.client.post(
            "/api/auth/login/",
            {"username": "pending@shop.com", "password": "StrongUserPass!987"},
            format="json",
        )
        self.assertEqual(resp_ident.status_code, status.HTTP_401_UNAUTHORIZED)

        resp_phone = self.client.post(
            "/api/auth/login/",
            {"phone": "9811122233", "password": "StrongUserPass!987"},
            format="json",
        )
        self.assertEqual(resp_phone.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("not verified", str(resp_phone.data["detail"]).lower())

    @patch("accounts.services.identity.StoreMembership.objects", return_value=[])
    def test_duplicate_legacy_emails_rejected_on_email_login_while_username_works(
        self, _mock_memberships
    ):
        User.objects.create_user(
            username="shop_alpha", email="dup@legacy.com", password="AlphaPassword!123"
        )
        User.objects.create_user(
            username="shop_beta", email="DUP@legacy.com", password="BetaPassword!123"
        )

        # Ambiguous email lookup rejected cleanly
        dup_resp = self.client.post(
            "/api/auth/login/",
            {"username": "dup@legacy.com", "password": "AlphaPassword!123"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("multiple accounts", str(dup_resp.data["detail"]).lower())

        # Both distinct usernames continue working without data loss
        for uname, pwd in (
            ("shop_alpha", "AlphaPassword!123"),
            ("shop_beta", "BetaPassword!123"),
        ):
            ok_resp = self.client.post(
                "/api/auth/login/",
                {"username": uname, "password": pwd},
                format="json",
            )
            self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(ok_resp.data["user"]["username"], uname)

    @patch("accounts.views_admin.record_platform_audit")
    def test_super_admin_login_and_me_remain_compatible(self, _mock_audit):
        admin = User.objects.create_superuser(
            username="platform_admin",
            email="platform_admin@billing.com",
            password="AdminPassword!987",
        )
        login_resp = self.client.post(
            "/api/admin/auth/login/",
            {"username": "platform_admin", "password": "AdminPassword!987"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data["user"]["role"], "SUPER_ADMIN")

        me_resp = self.client.get(
            "/api/admin/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}",
        )
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data["id"], admin.id)

    @patch("accounts.services.identity.Store")
    @patch("accounts.services.identity.StoreMembership")
    def test_auth_me_with_store_and_without_store(
        self, mock_membership_cls, mock_store_cls
    ):
        # 1. User with NO store membership
        user_no_store = User.objects.create_user(
            username="usr_nostore", email="nostore@shop.com", password="NoStorePassword!123"
        )
        UserIdentity.objects.create(
            user=user_no_store, email="nostore@shop.com", email_verified=True
        )
        mock_membership_cls.objects.return_value = []

        self.client.force_authenticate(user=user_no_store)
        resp_empty = self.client.get("/api/auth/me/")
        self.assertEqual(resp_empty.status_code, status.HTTP_200_OK)
        self.assertEqual(
            resp_empty.data,
            {
                "id": user_no_store.id,
                "username": "usr_nostore",
                "full_name": "usr_nostore",
                "email": "nostore@shop.com",
                "email_verified": True,
                "phone": None,
                "phone_verified": False,
                "google_linked": False,
                "has_usable_password": True,
                "has_store": False,
                "stores": [],
                "active_store_id": None,
                "role": None,
                "permissions": [],
                "requires_shop_setup": True,
            },
        )

        # 2. User with store membership
        user_with_store = User.objects.create_user(
            username="usr_withstore",
            email="withstore@shop.com",
            password="WithStorePassword!123",
        )
        UserIdentity.objects.create(
            user=user_with_store,
            email="withstore@shop.com",
            email_verified=True,
            phone="+919800011122",
            phone_verified=True,
        )
        store_oid = ObjectId()
        self._mock_store_setup(
            mock_membership_cls,
            mock_store_cls,
            user_with_store,
            [{"id": store_oid, "name": "Metro Garments", "slug": "metro-garments", "role": "OWNER"}],
        )

        self.client.force_authenticate(user=user_with_store)
        resp_store = self.client.get("/api/auth/me/")
        self.assertEqual(resp_store.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_store.data["has_store"])
        self.assertFalse(resp_store.data["requires_shop_setup"])
        self.assertEqual(resp_store.data["active_store_id"], str(store_oid))
        self.assertEqual(resp_store.data["role"], "OWNER")
        self.assertEqual(resp_store.data["stores"][0]["slug"], "metro-garments")
        self.assertEqual(resp_store.data["phone"], "+919800011122")

    @patch("accounts.views.resolve_store_memberships")
    def test_auth_me_returns_503_when_mongodb_unavailable(self, mock_resolve):
        user = User.objects.create_user(
            username="usr_mongo_down", email="mdown@shop.com", password="PassWord!123"
        )
        UserIdentity.objects.create(user=user, email="mdown@shop.com", email_verified=True)
        mock_resolve.side_effect = ServerSelectionTimeoutError("MongoDB unreachable")
        self.client.force_authenticate(user=user)

        with self.assertLogs("accounts.views", level="ERROR"):
            resp = self.client.get("/api/auth/me/")

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(resp.data["database_available"], False)

    @patch("accounts.views.record_platform_audit")
    @patch("accounts.services.identity.StoreMembership.objects")
    def test_login_returns_503_and_does_not_issue_tokens_when_mongodb_unavailable(
        self, mock_membership_qs, _mock_audit
    ):
        user = User.objects.create_user(
            username="usr_login_mongo_down",
            email="login_down@shop.com",
            password="StrongPass!987",
        )
        UserIdentity.objects.create(
            user=user,
            email="login_down@shop.com",
            email_verified=True,
            allow_unverified_email_login=True,
        )
        mock_membership_qs.side_effect = ServerSelectionTimeoutError(
            "mongodb+srv://secret_user:secret_pass@cluster0.internal:27017 timeout"
        )

        with self.assertLogs("accounts.services.identity", level="ERROR"):
            resp = self.client.post(
                "/api/auth/login/",
                {"email": "login_down@shop.com", "password": "StrongPass!987"},
                format="json",
            )

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        body = resp.json()
        self.assertEqual(body["code"], "DATABASE_UNAVAILABLE")
        self.assertFalse(body["database_available"])
        self.assertNotIn("access", body)
        self.assertNotIn("refresh", body)
        self.assertNotIn("secret_pass", str(body))
        self.assertNotIn("cluster0", str(body))
        self.assertNotIn("ServerSelectionTimeoutError", str(body))


class PasswordRecoveryTests(APITestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        DummySmsProvider.sent_messages.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="usr_recover",
            email="recover@shop.com",
            password="OldPassword!987",
        )
        self.identity = UserIdentity.objects.create(
            user=self.user,
            email="recover@shop.com",
            email_verified=True,
            phone="+919876500001",
            phone_verified=True,
        )

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST_USER="",
        EMAIL_HOST_PASSWORD="",
        SMS_DELIVERY_PROVIDER=None,
    )
    def test_forgot_password_anti_enumeration_and_unconfigured_delivery(self):
        resp_existing = self.client.post(
            "/api/auth/forgot-password/",
            {"email": "recover@shop.com"},
            format="json",
        )
        resp_missing = self.client.post(
            "/api/auth/forgot-password/",
            {"email": "nonexistent@shop.com"},
            format="json",
        )
        self.assertEqual(resp_existing.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_missing.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_existing.data, resp_missing.data)
        self.assertFalse(resp_existing.data["delivery_configured"])
        self.assertEqual(AuthChallengeToken.objects.count(), 0)

        sms_existing = self.client.post(
            "/api/auth/forgot-password/",
            {"phone": "+919876500001"},
            format="json",
        )
        sms_missing = self.client.post(
            "/api/auth/forgot-password/",
            {"phone": "+919999988888"},
            format="json",
        )
        self.assertEqual(sms_existing.data, sms_missing.data)
        self.assertFalse(sms_existing.data["delivery_configured"])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="noreply@billing.test",
    )
    def test_email_password_reset_token_expiry_single_use_and_strength(self):
        unverified_user = User.objects.create_user(
            username="usr_unverified_rec",
            email="unverified_rec@shop.com",
            password="InitialPassword!987",
        )
        UserIdentity.objects.create(
            user=unverified_user, email="unverified_rec@shop.com", email_verified=False
        )
        # Unverified account gets identical response but generates no challenge
        unv_resp = self.client.post(
            "/api/auth/forgot-password/",
            {"email": "unverified_rec@shop.com"},
            format="json",
        )
        self.assertEqual(unv_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

        # Verified user receives single-use token (stored only as hash)
        ok_resp = self.client.post(
            "/api/auth/forgot-password/",
            {"email": "RECOVER@shop.com"},
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(ok_resp.data["delivery_configured"])
        self.assertEqual(len(mail.outbox), 1)

        challenge = AuthChallengeToken.objects.get(user=self.user, purpose="PASSWORD_RESET")
        raw_token = mail.outbox[0].body.split("\n\n")[1].strip()
        self.assertNotEqual(challenge.token_hash, raw_token)
        self.assertEqual(challenge.token_hash, hash_challenge_secret(raw_token))

        # Weak password fails AUTH_PASSWORD_VALIDATORS and keeps token unconsumed
        weak_resp = self.client.post(
            "/api/auth/reset-password/",
            {
                "email": "recover@shop.com",
                "token": raw_token,
                "new_password": "123",
            },
            format="json",
        )
        self.assertEqual(weak_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("new_password", weak_resp.data)

        # Valid reset updates password and consumes token
        reset_resp = self.client.post(
            "/api/auth/reset-password/",
            {
                "email": "recover@shop.com",
                "token": raw_token,
                "new_password": "BrandNewStrongPass!987",
            },
            format="json",
        )
        self.assertEqual(reset_resp.status_code, status.HTTP_200_OK)

        # Replay of consumed token must fail
        replay_resp = self.client.post(
            "/api/auth/reset-password/",
            {
                "email": "recover@shop.com",
                "token": raw_token,
                "new_password": "AnotherStrongPass!987",
            },
            format="json",
        )
        self.assertEqual(replay_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Password actually changed
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("BrandNewStrongPass!987"))

        # Expired token must fail
        AuthChallengeToken.objects.create(
            user=self.user,
            channel="EMAIL",
            purpose="PASSWORD_RESET",
            target="recover@shop.com",
            token_hash=hash_challenge_secret("expired-token-123"),
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        exp_resp = self.client.post(
            "/api/auth/reset-password/",
            {
                "email": "recover@shop.com",
                "token": "expired-token-123",
                "new_password": "YetAnotherStrongPass!987",
            },
            format="json",
        )
        self.assertEqual(exp_resp.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(
        SMS_DELIVERY_PROVIDER="accounts.tests_identity.DummySmsProvider",
    )
    def test_phone_otp_attempt_limits_and_forgot_password_rate_limiting(self):
        req_resp = self.client.post(
            "/api/auth/forgot-password/",
            {"phone": "9876500001"},
            format="json",
        )
        self.assertEqual(req_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(req_resp.data["delivery_configured"])
        self.assertEqual(len(DummySmsProvider.sent_messages), 1)
        sent_msg = DummySmsProvider.sent_messages[0]["message"]
        real_otp = [w.strip(".") for w in sent_msg.split() if w.strip(".").isdigit()][0]

        # Exhaust max_attempts (5) with wrong OTPs
        for attempt in range(5):
            bad_try = self.client.post(
                "/api/auth/reset-password/",
                {
                    "phone": "+919876500001",
                    "code": "000000",
                    "new_password": "BrandNewStrongPass!987",
                },
                format="json",
            )
            expected_status = (
                status.HTTP_429_TOO_MANY_REQUESTS
                if attempt == 4
                else status.HTTP_400_BAD_REQUEST
            )
            self.assertEqual(bad_try.status_code, expected_status)

        # Even the real OTP is now blocked once max_attempts reached
        locked_try = self.client.post(
            "/api/auth/reset-password/",
            {
                "phone": "+919876500001",
                "code": real_otp,
                "new_password": "BrandNewStrongPass!987",
            },
            format="json",
        )
        self.assertEqual(locked_try.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Rate limit on repeated /api/auth/forgot-password/ calls (limit=5 per target)
        for _ in range(4):
            ok_more = self.client.post(
                "/api/auth/forgot-password/",
                {"phone": "+919876500001"},
                format="json",
            )
            self.assertEqual(ok_more.status_code, status.HTTP_200_OK)

        throttled = self.client.post(
            "/api/auth/forgot-password/",
            {"phone": "+919876500001"},
            format="json",
        )
        self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="noreply@billing.test",
        SMS_DELIVERY_PROVIDER="accounts.tests_identity.DummySmsProvider",
    )
    def test_super_admin_and_staff_excluded_from_public_password_recovery(self):
        admin_user = User.objects.create_superuser(
            username="super_admin_protected",
            email="super_admin@platform.com",
            password="AdminOriginalPass!987",
        )
        UserIdentity.objects.create(
            user=admin_user,
            email="super_admin@platform.com",
            email_verified=True,
            phone="+919800099999",
            phone_verified=True,
        )
        staff_user = User.objects.create_user(
            username="staff_protected",
            email="staff@platform.com",
            password="StaffOriginalPass!987",
            is_staff=True,
        )
        UserIdentity.objects.create(
            user=staff_user,
            email="staff@platform.com",
            email_verified=True,
        )

        # Public forgot-password returns constant anti-enumeration 200 but sends nothing
        for payload in (
            {"email": "super_admin@platform.com"},
            {"phone": "+919800099999"},
            {"email": "staff@platform.com"},
        ):
            resp = self.client.post("/api/auth/forgot-password/", payload, format="json")
            self.assertEqual(resp.status_code, status.HTTP_200_OK)

        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(len(DummySmsProvider.sent_messages), 0)
        self.assertEqual(AuthChallengeToken.objects.count(), 0)

        # Even a pre-existing challenge token cannot reset a superuser or staff password
        AuthChallengeToken.objects.create(
            user=admin_user,
            channel="EMAIL",
            purpose="PASSWORD_RESET",
            target="super_admin@platform.com",
            token_hash=hash_challenge_secret("crafted-admin-token"),
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        AuthChallengeToken.objects.create(
            user=staff_user,
            channel="EMAIL",
            purpose="PASSWORD_RESET",
            target="staff@platform.com",
            token_hash=hash_challenge_secret("crafted-staff-token"),
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        admin_reset = self.client.post(
            "/api/auth/reset-password/",
            {
                "email": "super_admin@platform.com",
                "token": "crafted-admin-token",
                "new_password": "HackedAdminPass!987",
            },
            format="json",
        )
        self.assertEqual(admin_reset.status_code, status.HTTP_400_BAD_REQUEST)
        admin_user.refresh_from_db()
        self.assertTrue(admin_user.check_password("AdminOriginalPass!987"))

        staff_reset = self.client.post(
            "/api/auth/reset-password/",
            {
                "email": "staff@platform.com",
                "token": "crafted-staff-token",
                "new_password": "HackedStaffPass!987",
            },
            format="json",
        )
        self.assertEqual(staff_reset.status_code, status.HTTP_400_BAD_REQUEST)
        staff_user.refresh_from_db()
        self.assertTrue(staff_user.check_password("StaffOriginalPass!987"))

    @override_settings(
        CACHES={
            "default": {
                "BACKEND": "django.core.cache.backends.db.DatabaseCache",
                "LOCATION": "django_shared_cache",
            }
        },
        TRUSTED_PROXY_COUNT=1,
    )
    def test_shared_database_cache_rate_limit_and_trusted_proxy_ip(self):
        cache.clear()
        # Spoofed leftmost X-Forwarded-For values are ignored; only trusted proxy hop is used
        for idx in range(15):
            resp = self.client.post(
                "/api/auth/forgot-password/",
                {"email": f"missing{idx}@shop.com"},
                format="json",
                HTTP_X_FORWARDED_FOR=f"10.0.0.{idx + 1}, 203.0.113.50",
                REMOTE_ADDR="127.0.0.1",
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # 16th attempt from same real client IP with another spoofed leftmost IP is throttled
        blocked = self.client.post(
            "/api/auth/forgot-password/",
            {"email": "missing99@shop.com"},
            format="json",
            HTTP_X_FORWARDED_FOR="192.0.2.250, 203.0.113.50",
            REMOTE_ADDR="127.0.0.1",
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    @override_settings(TRUSTED_PROXY_COUNT=0, TRUSTED_PROXY_HEADER="")
    def test_untrusted_forwarded_ip_ignored_when_zero_trusted_proxies(self):
        req_factory = SimpleNamespace(
            META={
                "HTTP_X_FORWARDED_FOR": "198.51.100.77",
                "REMOTE_ADDR": "192.168.1.25",
            }
        )
        self.assertEqual(get_request_ip(req_factory), "192.168.1.25")

    def test_atomic_rate_limit_concurrency_enforces_exact_limit(self):
        cache.clear()

        def worker_call(_):
            try:
                enforce_rate_limit("conc_scope", "shared_target", limit=5, window_seconds=60)
                return "ok"
            except RateLimitExceededError:
                return "limited"

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(worker_call, range(12)))

        self.assertEqual(results.count("ok"), 5)
        self.assertEqual(results.count("limited"), 7)

    def test_cache_backend_failure_fails_closed_with_503(self):
        with (
            patch("accounts.services.challenges.cache.add", side_effect=ConnectionError("Redis down")),
            self.assertLogs("accounts.services.challenges", level="ERROR"),
        ):
            with self.assertRaises(RateLimitBackendUnavailableError):
                enforce_rate_limit("fail_closed", "target", limit=5, window_seconds=60)

            forgot_resp = self.client.post(
                "/api/auth/forgot-password/",
                {"email": "recover@shop.com"},
                format="json",
            )
            self.assertEqual(forgot_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

            reset_resp = self.client.post(
                "/api/auth/reset-password/",
                {
                    "email": "recover@shop.com",
                    "token": "abc",
                    "new_password": "StrongPassword!987",
                },
                format="json",
            )
            self.assertEqual(reset_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)


class IdentityMigrationCompatibilityTests(TransactionTestCase):
    def test_backfill_migration_handles_unique_blank_and_duplicate_legacy_emails(self):
        executor = MigrationExecutor(connection)
        auth_leaf = [node for node in executor.loader.graph.leaf_nodes() if node[0] == "auth"][0]
        target_before = [("accounts", "0001_initial"), auth_leaf]
        executor.migrate(target_before)
        old_apps = executor.loader.project_state(target_before).apps
        OldUser = old_apps.get_model("auth", "User")

        u_unique = OldUser.objects.create(username="u_unique", email="  Unique@Shop.COM ", password="x")
        u_blank = OldUser.objects.create(username="u_blank", email="", password="x")
        u_dup1 = OldUser.objects.create(username="u_dup1", email="shared@shop.com", password="x")
        u_dup2 = OldUser.objects.create(username="u_dup2", email="SHARED@SHOP.COM", password="x")

        executor = MigrationExecutor(connection)
        target_after = [("accounts", "0004_create_shared_cache_table"), auth_leaf]
        executor.migrate(target_after)
        new_apps = executor.loader.project_state(target_after).apps
        NewUser = new_apps.get_model("auth", "User")
        NewIdentity = new_apps.get_model("accounts", "UserIdentity")

        # All legacy auth_user records preserved untouched
        self.assertEqual(NewUser.objects.count(), 4)
        self.assertEqual(NewIdentity.objects.count(), 4)

        id_unique = NewIdentity.objects.get(user_id=u_unique.id)
        self.assertEqual(id_unique.email, "unique@shop.com")
        self.assertFalse(id_unique.email_verified)

        id_blank = NewIdentity.objects.get(user_id=u_blank.id)
        self.assertIsNone(id_blank.email)

        id_dup1 = NewIdentity.objects.get(user_id=u_dup1.id)
        id_dup2 = NewIdentity.objects.get(user_id=u_dup2.id)
        self.assertIsNone(id_dup1.email)
        self.assertIsNone(id_dup2.email)

        # Verify shared cache table exists cleanly after 0004 migration
        self.assertIn("django_shared_cache", connection.introspection.table_names())

        # Reverse from 0004 -> 0002 keeps UserIdentity records intact (noop on 0003)
        executor = MigrationExecutor(connection)
        executor.migrate([("accounts", "0002_authchallengetoken_useridentity"), auth_leaf])
        self.assertEqual(NewIdentity.objects.count(), 4)

        # Ensure full leaf migration state is restored for remaining tests
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
