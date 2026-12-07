from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import jwt
from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from accounts.models import AccountRecoveryRequest, UserIdentity
from accounts.services.challenges import hash_challenge_secret

User = get_user_model()


class OpenRegistrationV1Tests(APITestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()

    @patch("accounts.services.registration.is_public_registration_enabled", return_value=True)
    @patch("accounts.views.is_public_registration_enabled", return_value=True)
    @patch("accounts.services.identity.StoreMembership.objects", return_value=[])
    @patch("accounts.services.registration.record_platform_audit")
    @patch("accounts.views.record_platform_audit")
    def test_open_signup_without_otp_validates_fields_normalizes_and_allows_unverified_login(
        self,
        _mock_view_audit,
        mock_reg_audit,
        _mock_memberships,
        _mock_cfg_enabled,
        _mock_reg_enabled,
    ):
        # Mismatched confirm_password & invalid phone rejected server-side
        bad_resp = self.client.post(
            "/api/auth/register/",
            {
                "full_name": "Aravind Kumar",
                "email": "Owner@Shop.IN",
                "phone": "123",
                "password": "StrongPassword#2026",
                "confirm_password": "DifferentPassword#2026",
            },
            format="json",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", bad_resp.data)
        self.assertIn("confirm_password", bad_resp.data)

        # Valid open signup succeeds even with dummy email backend (no OTP generated or emailed)
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend"):
            ok_resp = self.client.post(
                "/api/auth/register/",
                {
                    "full_name": "  Aravind   Kumar  ",
                    "email": "  Owner@Kanakku.IN ",
                    "phone": "9876543210",
                    "password": "StrongPassword#2026",
                    "confirm_password": "StrongPassword#2026",
                },
                HTTP_IDEMPOTENCY_KEY="reg-idem-key-1",
                format="json",
            )
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(ok_resp.data["verification_required"])
        self.assertIn("access", ok_resp.data)
        self.assertFalse(ok_resp.data["user"]["email_verified"])
        self.assertEqual(ok_resp.data["user"]["email"], "owner@kanakku.in")
        self.assertEqual(ok_resp.data["user"]["phone"], "+919876543210")
        self.assertEqual(len(mail.outbox), 0)

        ident = UserIdentity.objects.get(email="owner@kanakku.in")
        self.assertFalse(ident.email_verified)
        self.assertFalse(ident.phone_verified)
        self.assertTrue(ident.allow_unverified_email_login)
        self.assertEqual(ident.registration_policy, "OPEN_V1")

        # Audit logged without secrets
        mock_reg_audit.assert_called_once()
        self.assertEqual(mock_reg_audit.call_args.kwargs["action"], "USER_REGISTERED")
        self.assertNotIn("StrongPassword#2026", str(mock_reg_audit.call_args.kwargs))

        # Idempotent retry with identical key + payload returns same user without duplicate account
        with patch("accounts.services.registration.lookup_idempotent_response", return_value=({"user_id": ident.user_id}, 201, False)):
            retry_resp = self.client.post(
                "/api/auth/register/",
                {
                    "full_name": "Aravind Kumar",
                    "email": "owner@kanakku.in",
                    "phone": "+919876543210",
                    "password": "StrongPassword#2026",
                    "confirm_password": "StrongPassword#2026",
                },
                HTTP_IDEMPOTENCY_KEY="reg-idem-key-1",
                format="json",
            )
        self.assertEqual(retry_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(retry_resp.data["user"]["id"], ok_resp.data["user"]["id"])
        self.assertEqual(UserIdentity.objects.filter(email="owner@kanakku.in").count(), 1)

        # Case-insensitive duplicate email rejected with 409
        dup_email = self.client.post(
            "/api/auth/register/",
            {
                "full_name": "Another Owner",
                "email": "OWNER@kanakku.in",
                "phone": "9876543211",
                "password": "StrongPassword#2026",
                "confirm_password": "StrongPassword#2026",
            },
            format="json",
        )
        self.assertEqual(dup_email.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(dup_email.data["code"], "ACCOUNT_ALREADY_EXISTS")

        # Duplicate phone rejected safely with 409
        dup_phone = self.client.post(
            "/api/auth/register/",
            {
                "full_name": "Another Owner",
                "email": "second@kanakku.in",
                "phone": "09876543210",
                "password": "StrongPassword#2026",
                "confirm_password": "StrongPassword#2026",
            },
            format="json",
        )
        self.assertEqual(dup_phone.status_code, status.HTTP_409_CONFLICT)

        # Unverified OPEN_V1 user can log in via Email + Password & JWT preserves unverified flag via /me/
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "OWNER@kanakku.in", "password": "StrongPassword#2026"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(login_resp.data["user"]["email_verified"])
        claims = jwt.decode(login_resp.data["access"], options={"verify_signature": False})
        self.assertEqual(claims["email"], "owner@kanakku.in")

    @patch("accounts.views.record_platform_audit")
    def test_login_rate_limiting_and_failed_login_audit(self, mock_audit):
        User.objects.create_user(
            username="usr_ratelimit",
            email="rl@kanakku.in",
            password="StrongPassword#2026",
        )
        for _ in range(15):
            resp = self.client.post(
                "/api/auth/login/",
                {"email": "rl@kanakku.in", "password": "WrongPassword#1"},
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        throttled = self.client.post(
            "/api/auth/login/",
            {"email": "rl@kanakku.in", "password": "StrongPassword#2026"},
            format="json",
        )
        self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(mock_audit.call_args.kwargs["action"], "USER_LOGIN_FAILED")

    def test_captcha_fail_closed_when_secret_missing_and_validates_when_configured(self):
        with override_settings(
            CAPTCHA_ENABLED=True,
            CAPTCHA_PROVIDER="turnstile",
            CAPTCHA_SECRET_KEY="",
            CAPTCHA_SITE_KEY="site_key_only",
        ):
            cfg = self.client.get("/api/auth/onboarding/config/")
            self.assertTrue(cfg.data["captcha"]["enabled"])
            self.assertFalse(cfg.data["captcha"]["configured"])

            # Never treats missing secret as valid
            reg_misconfigured = self.client.post(
                "/api/auth/register/",
                {
                    "full_name": "Test",
                    "email": "cap@kanakku.in",
                    "phone": "9876543210",
                    "password": "StrongPassword#2026",
                    "confirm_password": "StrongPassword#2026",
                    "captcha_token": "anything",
                },
                format="json",
            )
            self.assertEqual(reg_misconfigured.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
            self.assertEqual(reg_misconfigured.data["code"], "CAPTCHA_MISCONFIGURED")

        with override_settings(
            CAPTCHA_ENABLED=True,
            CAPTCHA_PROVIDER="turnstile",
            CAPTCHA_SECRET_KEY="turnstile_secret_123",
            CAPTCHA_SITE_KEY="turnstile_site_123",
        ), patch("accounts.services.registration.is_public_registration_enabled", return_value=True):
            missing_tok = self.client.post(
                "/api/auth/register/",
                {
                    "full_name": "Test",
                    "email": "cap@kanakku.in",
                    "phone": "9876543210",
                    "password": "StrongPassword#2026",
                    "confirm_password": "StrongPassword#2026",
                },
                format="json",
            )
            self.assertEqual(missing_tok.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(missing_tok.data["code"], "CAPTCHA_REQUIRED")

            with patch(
                "accounts.services.bot_protection.requests.post",
                return_value=SimpleNamespace(status_code=200, json=lambda: {"success": False}),
            ):
                failed_tok = self.client.post(
                    "/api/auth/register/",
                    {
                        "full_name": "Test",
                        "email": "cap@kanakku.in",
                        "phone": "9876543210",
                        "password": "StrongPassword#2026",
                        "confirm_password": "StrongPassword#2026",
                        "captcha_token": "bad-token",
                    },
                    format="json",
                )
            self.assertEqual(failed_tok.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(failed_tok.data["code"], "CAPTCHA_FAILED")


class ShopProvisioningOneShopAndTrialTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="usr_openv1",
            email="shopowner@kanakku.in",
            password="StrongPassword#2026",
            first_name="Aravind",
            last_name="Kumar",
        )
        self.identity = UserIdentity.objects.create(
            user=self.user,
            email="shopowner@kanakku.in",
            email_verified=False,
            phone="+919876543210",
            phone_verified=False,
            allow_unverified_email_login=True,
            registration_policy="OPEN_V1",
        )
        self.client.force_authenticate(user=self.user)

    @patch("accounts.services.onboarding.notify_store_owner")
    @patch("accounts.services.onboarding.record_platform_audit")
    @patch("accounts.services.onboarding.lookup_idempotent_response", return_value=(None, None, False))
    @patch("accounts.services.onboarding.save_idempotent_response")
    @patch("accounts.services.onboarding.build_auth_session_payload")
    @patch("accounts.services.onboarding.StoreProfile")
    @patch("accounts.services.onboarding.StoreMembership")
    @patch("accounts.services.onboarding.Store")
    @patch("accounts.services.onboarding._resolve_trial_and_free_plans")
    def test_unverified_open_v1_provisioning_one_shop_trial_and_idempotency(
        self,
        mock_plans,
        mock_store_cls,
        mock_membership_cls,
        mock_profile_cls,
        mock_build_session,
        _mock_save_idem,
        _mock_lookup_idem,
        _mock_audit,
        _mock_notify,
    ):
        trial_plan = SimpleNamespace(id=ObjectId(), name="Pro", code="PRO")
        free_plan = SimpleNamespace(id=ObjectId(), name="Free", code="FREE")
        mock_plans.return_value = (trial_plan, free_plan)

        # Simulate slug available + no existing memberships initially
        mock_store_cls.objects.return_value.first.return_value = None
        mock_membership_cls.objects.return_value = []

        created_store_id = ObjectId()
        created_store = MagicMock()
        created_store.id = created_store_id
        created_store.name = "Aravind Silks"
        created_store.slug = "aravind-silks"
        created_store.status = "TRIAL"
        created_store.plan_starts_at = datetime.utcnow()
        created_store.plan_expires_at = created_store.plan_starts_at + timedelta(days=14)
        mock_store_cls.return_value = created_store

        created_membership = MagicMock()
        created_membership.id = ObjectId()
        mock_membership_cls.return_value = created_membership

        created_profile = MagicMock()
        created_profile.id = ObjectId()
        created_profile.email = "shopowner@kanakku.in"
        mock_profile_cls.return_value = created_profile

        mock_build_session.return_value = {
            "access": "jwt-access",
            "refresh": "jwt-refresh",
            "user": {
                "id": self.user.id,
                "active_store_id": str(created_store_id),
                "role": "OWNER",
                "requires_shop_setup": False,
            },
        }

        resp = self.client.post(
            "/api/onboarding/shop/",
            {
                "name": "Aravind Silks",
                "slug": "aravind-silks",
                "business_type": "Clothing & Textile Retail",
                "city": "Chennai",
                "gst_enabled": False,
            },
            HTTP_IDEMPOTENCY_KEY="shop-idem-1",
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(resp.data["already_provisioned"])
        self.assertTrue(resp.data["trial_activated"])
        self.assertEqual(resp.data["trial_days"], 14)

        self.identity.refresh_from_db()
        self.assertTrue(self.identity.initial_trial_consumed)

        # Second call with active membership returns already_provisioned=True and does NOT create 2nd shop/trial
        existing_m = SimpleNamespace(
            user_id=str(self.user.id), store_id=str(created_store_id), role="OWNER", is_active=True
        )
        mock_membership_cls.objects.side_effect = lambda **kw: [existing_m]
        mock_store_cls.objects.side_effect = lambda **kw: SimpleNamespace(
            first=lambda: created_store if str(kw.get("id")) == str(created_store_id) else None
        )
        retry_resp = self.client.post(
            "/api/onboarding/shop/",
            {"name": "Second Shop Attempt", "slug": "second-shop", "city": "Madurai"},
            format="json",
        )
        self.assertEqual(retry_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(retry_resp.data["already_provisioned"])
        self.assertEqual(retry_resp.data["shop"]["slug"], "aravind-silks")

        # Even if store was later deleted, account remains locked to one-shop initial limit (403)
        mock_store_cls.objects.side_effect = lambda **kw: SimpleNamespace(first=lambda: None)
        blocked_resp = self.client.post(
            "/api/onboarding/shop/",
            {"name": "Another Shop", "slug": "another-shop", "city": "Madurai"},
            format="json",
        )
        self.assertEqual(blocked_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(blocked_resp.data["code"], "ONE_SHOP_LIMIT_REACHED")

    @patch("accounts.services.onboarding.StoreProfile")
    @patch("accounts.services.onboarding.StoreMembership")
    @patch("accounts.services.onboarding.Store")
    @patch("accounts.services.onboarding._resolve_trial_and_free_plans")
    def test_partial_provisioning_failure_rolls_back_and_preserves_trial_eligibility(
        self,
        mock_plans,
        mock_store_cls,
        mock_membership_cls,
        mock_profile_cls,
    ):
        trial_plan = SimpleNamespace(id=ObjectId(), name="Pro", code="PRO")
        mock_plans.return_value = (trial_plan, None)
        mock_store_cls.objects.return_value.first.return_value = None
        mock_membership_cls.objects.return_value = []

        created_store = MagicMock()
        created_store.id = ObjectId()
        mock_store_cls.return_value = created_store

        created_membership = MagicMock()
        created_membership.id = ObjectId()
        mock_membership_cls.return_value = created_membership

        failing_profile = MagicMock()
        failing_profile.id = None
        failing_profile.save.side_effect = RuntimeError("Mongo write failed")
        mock_profile_cls.return_value = failing_profile

        with self.assertLogs("accounts.services.onboarding", level="ERROR"):
            resp = self.client.post(
                "/api/onboarding/shop/",
                {"name": "Rollback Shop", "city": "Coimbatore"},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.data["code"], "PROVISIONING_FAILED")
        created_membership.delete.assert_called_once()
        created_store.delete.assert_called_once()
        self.identity.refresh_from_db()
        self.assertFalse(self.identity.initial_trial_consumed)


class SupportAssistedRecoveryOptionBTests(APITestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username="superadmin@kanakku.in",
            email="superadmin@kanakku.in",
            password="AdminPassword#2026",
        )
        self.owner = User.objects.create_user(
            username="usr_unverified_owner",
            email="unverified_owner@kanakku.in",
            password="OldPassword#2026",
            first_name="Meera",
            last_name="Textiles",
        )
        self.owner_identity = UserIdentity.objects.create(
            user=self.owner,
            email="unverified_owner@kanakku.in",
            email_verified=False,
            phone="+919800012345",
            phone_verified=False,
            allow_unverified_email_login=True,
            registration_policy="OPEN_V1",
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    @patch("accounts.services.recovery.record_platform_audit")
    @patch("accounts.services.recovery._safe_owner_shops_summary", return_value=[])
    def test_end_to_end_support_recovery_security_single_use_and_audit(
        self,
        _mock_shops,
        mock_audit,
    ):
        # 1. Unverified email CANNOT receive automated reset codes
        with override_settings(DEFAULT_FROM_EMAIL="noreply@kanakku.test"):
            forgot = self.client.post(
                "/api/auth/forgot-password/",
                {"email": "unverified_owner@kanakku.in"},
                format="json",
            )
        self.assertEqual(forgot.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

        # 2. Public anti-enumeration on /api/auth/recovery-requests/ (same 202 payload for missing vs admin vs existing)
        sub_missing = self.client.post(
            "/api/auth/recovery-requests/",
            {
                "identifier": "doesnotexist@kanakku.in",
                "claimed_full_name": "Someone",
                "contact_phone": "9876500000",
            },
            HTTP_REMOTE_ADDR="127.0.0.10",
            format="json",
        )
        sub_admin = self.client.post(
            "/api/auth/recovery-requests/",
            {
                "identifier": "superadmin@kanakku.in",
                "claimed_full_name": "Admin",
                "contact_phone": "9876500001",
            },
            HTTP_REMOTE_ADDR="127.0.0.11",
            format="json",
        )
        sub_owner = self.client.post(
            "/api/auth/recovery-requests/",
            {
                "identifier": "unverified_owner@kanakku.in",
                "claimed_full_name": "Meera Textiles",
                "claimed_shop_name": "Meera Boutique",
                "contact_phone": "9800012345",
                "reason": "Forgot password after browser reset",
            },
            HTTP_REMOTE_ADDR="127.0.0.12",
            format="json",
        )
        self.assertEqual(sub_missing.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(sub_admin.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(sub_owner.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(sub_missing.data, sub_owner.data)
        self.assertEqual(sub_admin.data, sub_owner.data)

        # Only real non-privileged shop owner created an actionable queue row
        self.assertEqual(AccountRecoveryRequest.objects.count(), 1)
        rec = AccountRecoveryRequest.objects.first()
        self.assertEqual(rec.status, "PENDING")

        # 3. Non-admin users & anonymous users cannot access Super Admin recovery queue
        anon_q = self.client.get("/api/admin/recovery-requests/")
        self.assertEqual(anon_q.status_code, status.HTTP_401_UNAUTHORIZED)

        owner_client = APIClient()
        owner_client.force_authenticate(user=self.owner)
        forbidden_q = owner_client.get("/api/admin/recovery-requests/")
        self.assertEqual(forbidden_q.status_code, status.HTTP_403_FORBIDDEN)
        forbidden_approve = owner_client.post(
            f"/api/admin/recovery-requests/{rec.id}/approve/",
            {"verification_notes": "Attempt bypass"},
            format="json",
        )
        self.assertEqual(forbidden_approve.status_code, status.HTTP_403_FORBIDDEN)

        # 4. Super Admin review & approval requires verification evidence, issues token once, never emails unverified email
        admin_client = APIClient()
        admin_client.force_authenticate(user=self.admin)
        list_resp = admin_client.get("/api/admin/recovery-requests/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data["results"]), 1)

        no_notes = admin_client.post(
            f"/api/admin/recovery-requests/{rec.id}/approve/",
            {"verification_notes": ""},
            format="json",
        )
        self.assertEqual(no_notes.status_code, status.HTTP_400_BAD_REQUEST)

        review_resp = admin_client.post(
            f"/api/admin/recovery-requests/{rec.id}/review/",
            {
                "verification_notes": "Called registered phone +919800012345 and verified owner name.",
                "evidence_checklist": {"phone_callback_verified": True, "owner_name_matched": True},
            },
            format="json",
        )
        self.assertEqual(review_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(review_resp.data["status"], "UNDER_REVIEW")

        approve_resp = admin_client.post(
            f"/api/admin/recovery-requests/{rec.id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_resp["Cache-Control"], "no-store")
        raw_token = approve_resp.data["recovery_token"]
        self.assertEqual(len(mail.outbox), 0)

        rec.refresh_from_db()
        self.assertNotEqual(rec.recovery_token_hash, raw_token)
        self.assertEqual(rec.recovery_token_hash, hash_challenge_secret(raw_token))

        # 5. Wrong token fails & tracks attempts; valid single-use token resets password; replay fails
        bad_complete = self.client.post(
            "/api/auth/recovery-requests/complete/",
            {
                "identifier": "unverified_owner@kanakku.in",
                "token": "wrong-token-value",
                "new_password": "BrandNewPassword#2026",
                "confirm_password": "BrandNewPassword#2026",
            },
            format="json",
        )
        self.assertEqual(bad_complete.status_code, status.HTTP_400_BAD_REQUEST)

        ok_complete = self.client.post(
            "/api/auth/recovery-requests/complete/",
            {
                "identifier": "unverified_owner@kanakku.in",
                "token": raw_token,
                "new_password": "BrandNewPassword#2026",
                "confirm_password": "BrandNewPassword#2026",
            },
            format="json",
        )
        self.assertEqual(ok_complete.status_code, status.HTTP_200_OK)

        # Replay rejected
        replay = self.client.post(
            "/api/auth/recovery-requests/complete/",
            {
                "identifier": "unverified_owner@kanakku.in",
                "token": raw_token,
                "new_password": "ThirdPassword#2026",
                "confirm_password": "ThirdPassword#2026",
            },
            format="json",
        )
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)

        # New password works for login
        login_new = self.client.post(
            "/api/auth/login/",
            {"email": "unverified_owner@kanakku.in", "password": "BrandNewPassword#2026"},
            format="json",
        )
        self.assertEqual(login_new.status_code, status.HTTP_200_OK)

        # Verify audit events recorded without raw token or password
        actions = [call.kwargs["action"] for call in mock_audit.call_args_list]
        for expected_action in (
            "RECOVERY_REQUEST_SUBMITTED",
            "RECOVERY_REQUEST_REVIEWED",
            "RECOVERY_REQUEST_APPROVED",
            "RECOVERY_TOKEN_ISSUED",
            "RECOVERY_TOKEN_CONSUMED",
            "PASSWORD_RECOVERY_COMPLETED",
        ):
            self.assertIn(expected_action, actions)
        all_audit_str = str([call.kwargs for call in mock_audit.call_args_list])
        self.assertNotIn(raw_token, all_audit_str)
        self.assertNotIn("BrandNewPassword#2026", all_audit_str)

    @patch("accounts.services.recovery.record_platform_audit")
    def test_recovery_rate_limit_expiry_and_reject(self, _mock_audit):
        # Expired approved token fails
        rec = AccountRecoveryRequest.objects.create(
            reference_code="REC-EXP001",
            user=self.owner,
            submitted_identifier="unverified_owner@kanakku.in",
            claimed_full_name="Meera",
            contact_phone="+919800012345",
            status="APPROVED",
            recovery_token_hash=hash_challenge_secret("expired-rec-tok"),
            token_expires_at=timezone.now() - timedelta(minutes=2),
        )
        exp_resp = self.client.post(
            "/api/auth/recovery-requests/complete/",
            {
                "identifier": "unverified_owner@kanakku.in",
                "token": "expired-rec-tok",
                "new_password": "BrandNewPassword#2026",
                "confirm_password": "BrandNewPassword#2026",
            },
            format="json",
        )
        self.assertEqual(exp_resp.status_code, status.HTTP_400_BAD_REQUEST)
        rec.refresh_from_db()
        self.assertEqual(rec.status, "EXPIRED")

        # Reject workflow
        rec2 = AccountRecoveryRequest.objects.create(
            reference_code="REC-REJ002",
            user=self.owner,
            submitted_identifier="unverified_owner@kanakku.in",
            claimed_full_name="Meera",
            contact_phone="+919800012345",
            status="PENDING",
        )
        admin_client = APIClient()
        admin_client.force_authenticate(user=self.admin)
        rej_resp = admin_client.post(
            f"/api/admin/recovery-requests/{rec2.id}/reject/",
            {"rejection_reason": "Caller could not confirm shop registration details."},
            format="json",
        )
        self.assertEqual(rej_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(rej_resp.data["status"], "REJECTED")

        # Rate limit on public recovery submission (5 per IP)
        for idx in range(5):
            ok_req = self.client.post(
                "/api/auth/recovery-requests/",
                {
                    "identifier": f"user{idx}@kanakku.in",
                    "claimed_full_name": "Owner",
                    "contact_phone": "9876543210",
                },
                format="json",
            )
            self.assertEqual(ok_req.status_code, status.HTTP_202_ACCEPTED)

        rl_req = self.client.post(
            "/api/auth/recovery-requests/",
            {
                "identifier": "user6@kanakku.in",
                "claimed_full_name": "Owner",
                "contact_phone": "9876543210",
            },
            format="json",
        )
        self.assertEqual(rl_req.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class SuperAdminOwnerVerificationVisibilityTests(APITestCase):
    def test_super_admin_shop_summary_exposes_owner_email_verification_status(self):
        from tenants.views_admin import _get_owner_info

        owner = User.objects.create_user(
            username="usr_sa_vis",
            email="sa_vis@kanakku.in",
            password="StrongPassword#2026",
            first_name="Kiran",
            last_name="Rao",
        )
        UserIdentity.objects.create(
            user=owner,
            email="sa_vis@kanakku.in",
            email_verified=False,
            phone="+919811199999",
            phone_verified=False,
            allow_unverified_email_login=True,
            registration_policy="OPEN_V1",
        )

        with patch("tenants.views_admin.StoreMembership") as mock_m:
            mock_m.objects.return_value.first.return_value = SimpleNamespace(
                user_id=str(owner.id), role="OWNER", is_active=True
            )
            info = _get_owner_info("store_123", None)

        self.assertEqual(info["email"], "sa_vis@kanakku.in")
        self.assertFalse(info["email_verified"])
        self.assertEqual(info["registration_policy"], "OPEN_V1")
