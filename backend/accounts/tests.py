import os
from io import StringIO
from unittest.mock import patch

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from mongoengine.errors import ValidationError as MongoValidationError
from pymongo.errors import ServerSelectionTimeoutError
from rest_framework import status
from rest_framework.renderers import JSONRenderer
from rest_framework.test import APIClient, APITestCase

from accounts.models import SuperAdminBootstrapState
from accounts.views_admin import AdminMeAPIView
from config.audit_logger import record_platform_audit

User = get_user_model()

STRONG_BOOTSTRAP_SECRET = "prod-bootstrap-secret-with-at-least-32-chars-987654321"


class SuperAdminBootstrapTests(APITestCase):
    def setUp(self):
        self.client = APIClient()

    def test_bootstrap_disabled_when_secret_missing_or_weak(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SUPERADMIN_BOOTSTRAP_SECRET", None)
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "rootadmin",
                    "email": "root@company.com",
                    "password": "StrongAdminPassword!987",
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        with patch.dict(os.environ, {"SUPERADMIN_BOOTSTRAP_SECRET": "too-short-secret"}):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "rootadmin",
                    "email": "root@company.com",
                    "password": "StrongAdminPassword!987",
                },
                HTTP_X_BOOTSTRAP_SECRET="too-short-secret",
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
            self.assertFalse(User.objects.filter(is_superuser=True).exists())

    def test_bootstrap_rejects_invalid_secret_header(self):
        with patch.dict(
            os.environ, {"SUPERADMIN_BOOTSTRAP_SECRET": STRONG_BOOTSTRAP_SECRET}
        ):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "rootadmin",
                    "email": "root@company.com",
                    "password": "StrongAdminPassword!987",
                },
                HTTP_X_BOOTSTRAP_SECRET="wrong-secret-value-definitely-not-matching-32chars",
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
            self.assertFalse(User.objects.filter(is_superuser=True).exists())

    def test_bootstrap_validates_password_strength(self):
        with patch.dict(
            os.environ, {"SUPERADMIN_BOOTSTRAP_SECRET": STRONG_BOOTSTRAP_SECRET}
        ):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "rootadmin",
                    "email": "root@company.com",
                    "password": "123",
                },
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("password", resp.data)
            self.assertFalse(User.objects.filter(is_superuser=True).exists())

    @patch("accounts.views_admin.record_platform_audit")
    @patch("accounts.services.admin_bootstrap.record_platform_audit")
    def test_bootstrap_post_creates_super_admin_locks_forever_and_logs_in_via_admin_endpoint(
        self, mock_boot_audit, mock_login_audit
    ):
        with patch.dict(
            os.environ, {"SUPERADMIN_BOOTSTRAP_SECRET": STRONG_BOOTSTRAP_SECRET}
        ):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "prod_superadmin",
                    "email": "superadmin@company.com",
                    "password": "StrongAdminPassword!987",
                },
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            self.assertEqual(resp.data["user"]["username"], "prod_superadmin")
            self.assertEqual(resp.data["user"]["email"], "superadmin@company.com")
            self.assertEqual(resp.data["user"]["role"], "SUPER_ADMIN")
            self.assertTrue(resp.data["user"]["is_superuser"])
            self.assertTrue(resp.data["user"]["is_staff"])
            self.assertTrue(resp.data["user"]["is_platform_admin"])

            # Never expose password, secret, or JWT tokens in bootstrap response
            raw_text = str(resp.data)
            self.assertNotIn("StrongAdminPassword!987", raw_text)
            self.assertNotIn(STRONG_BOOTSTRAP_SECRET, raw_text)
            self.assertNotIn("access", resp.data)
            self.assertNotIn("refresh", resp.data)

            # Audit log call must not contain password or secret
            mock_boot_audit.assert_called_once()
            self.assertNotIn("StrongAdminPassword!987", str(mock_boot_audit.call_args))
            self.assertNotIn(STRONG_BOOTSTRAP_SECRET, str(mock_boot_audit.call_args))

            # Second attempt must be rejected with 403 even with valid secret
            resp_dup = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "second_admin",
                    "email": "second@company.com",
                    "password": "AnotherStrongPassword!987",
                },
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp_dup.status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(User.objects.filter(is_superuser=True).count(), 1)
            self.assertTrue(SuperAdminBootstrapState.objects.filter(completed=True).exists())

            # Verify existing Super Admin frontend login endpoint accepts the created account (via email and username)
            for identifier in ("prod_superadmin", "superadmin@company.com"):
                login_resp = self.client.post(
                    "/api/admin/auth/login/",
                    {"username": identifier, "password": "StrongAdminPassword!987"},
                    format="json",
                )
                self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(login_resp.data["user"]["role"], "SUPER_ADMIN")
                self.assertTrue(login_resp.data["user"]["is_platform_admin"])
                claims = jwt.decode(
                    login_resp.data["access"], options={"verify_signature": False}
                )
                self.assertTrue(claims["is_platform_admin"])
                self.assertEqual(claims["role"], "SUPER_ADMIN")

                me_resp = self.client.get(
                    "/api/admin/auth/me/",
                    HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}",
                )
                self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(me_resp.data["username"], "prod_superadmin")

            # Even if superuser is later deleted, SuperAdminBootstrapState keeps bootstrap locked
            User.objects.filter(username="prod_superadmin").delete()
            resp_after_delete = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "recreated",
                    "email": "recreated@company.com",
                    "password": "StrongAdminPassword!987",
                },
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp_after_delete.status_code, status.HTTP_403_FORBIDDEN)

    @patch("accounts.views_admin.record_platform_audit")
    @patch("accounts.services.admin_bootstrap.record_platform_audit")
    def test_bootstrap_management_command_from_env_vars_and_idempotency(
        self, mock_boot_audit, mock_login_audit
    ):
        env_vars = {
            "SUPERADMIN_BOOTSTRAP_SECRET": STRONG_BOOTSTRAP_SECRET,
            "SUPERADMIN_USERNAME": "env_superadmin",
            "SUPERADMIN_EMAIL": "env_admin@company.com",
            "SUPERADMIN_PASSWORD": "EnvSuperPassword!987",
        }
        out = StringIO()
        with patch.dict(os.environ, env_vars):
            call_command("bootstrap_superadmin", stdout=out)
            output = out.getvalue()
            self.assertIn("env_superadmin", output)
            self.assertNotIn("EnvSuperPassword!987", output)
            self.assertNotIn(STRONG_BOOTSTRAP_SECRET, output)

            # Second run must skip safely without duplicating
            out2 = StringIO()
            call_command("bootstrap_superadmin", stdout=out2)
            self.assertIn("already completed", out2.getvalue())
            self.assertEqual(User.objects.filter(is_superuser=True).count(), 1)

        # Verify frontend admin login accepts the command-created account
        login_resp = self.client.post(
            "/api/admin/auth/login/",
            {"username": "env_admin@company.com", "password": "EnvSuperPassword!987"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data["user"]["role"], "SUPER_ADMIN")

    def test_bootstrap_blocked_if_superuser_already_exists(self):
        User.objects.create_superuser(
            "existing_admin", "existing@company.com", "ExistingPass!987"
        )
        with patch.dict(
            os.environ, {"SUPERADMIN_BOOTSTRAP_SECRET": STRONG_BOOTSTRAP_SECRET}
        ):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {
                    "username": "attacker",
                    "email": "attacker@company.com",
                    "password": "StrongAdminPassword!987",
                },
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(User.objects.filter(is_superuser=True).count(), 1)

    def test_legacy_signup_and_admin_register_endpoints_do_not_exist(self):
        for path in ("/api/auth/signup/", "/api/admin/auth/register/"):
            resp = self.client.post(path, {}, format="json")
            self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        reg_resp = self.client.post("/api/auth/register/", {}, format="json")
        self.assertEqual(reg_resp.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("accounts.views_admin.record_platform_audit")
    @patch("accounts.services.admin_bootstrap.record_platform_audit")
    def test_bootstrap_strips_env_whitespace_and_supports_empty_post_body(
        self, mock_boot_audit, mock_login_audit
    ):
        env_vars = {
            "SUPERADMIN_BOOTSTRAP_SECRET": f"  {STRONG_BOOTSTRAP_SECRET}  ",
            "SUPERADMIN_USERNAME": "  env_trimmed_admin  ",
            "SUPERADMIN_EMAIL": "  Trimmed@Company.com  ",
            "SUPERADMIN_PASSWORD": "  TrimmedPass!987  ",
        }
        with patch.dict(os.environ, env_vars):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {},
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            self.assertEqual(resp.data["user"]["username"], "env_trimmed_admin")
            self.assertEqual(resp.data["user"]["email"], "trimmed@company.com")

        # Wrong password -> 401
        bad_login = self.client.post(
            "/api/admin/auth/login/",
            {"username": "env_trimmed_admin", "password": "WrongPassword!987"},
            format="json",
        )
        self.assertEqual(bad_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # Missing fields -> 400
        missing_login = self.client.post(
            "/api/admin/auth/login/",
            {"username": "env_trimmed_admin"},
            format="json",
        )
        self.assertEqual(missing_login.status_code, status.HTTP_400_BAD_REQUEST)

        # Non-dict JSON body -> clean 400 (not 500)
        list_login = self.client.post(
            "/api/admin/auth/login/",
            [],
            format="json",
        )
        self.assertEqual(list_login.status_code, status.HTTP_400_BAD_REQUEST)

        # Login with stripped password via "identifier" field -> 200 and protected endpoint access
        ok_login = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "trimmed@company.com", "password": "TrimmedPass!987"},
            format="json",
        )
        self.assertEqual(ok_login.status_code, status.HTTP_200_OK)
        token = ok_login.data["access"]

        # Protected Super Admin endpoints accept bootstrapped admin token
        with patch("tenants.views_admin.SubscriptionPlan") as mock_plan_cls, patch(
            "tenants.views_admin.Store"
        ) as mock_store_cls:
            mock_plan_cls.objects.order_by.return_value = []
            mock_store_cls._get_collection.return_value.aggregate.return_value = []
            plans_resp = self.client.get(
                "/api/admin/plans/",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            )
            self.assertEqual(plans_resp.status_code, status.HTTP_200_OK)

        # Non-super-admin user token is rejected on Super Admin endpoints
        shop_user = User.objects.create_user(
            username="shop_only", email="shop_only@company.com", password="ShopPass!987"
        )
        from rest_framework_simplejwt.tokens import RefreshToken

        shop_token = str(RefreshToken.for_user(shop_user).access_token)
        denied_resp = self.client.get(
            "/api/admin/plans/",
            HTTP_AUTHORIZATION=f"Bearer {shop_token}",
        )
        self.assertEqual(denied_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_settings_normalize_host_strips_scheme_and_path(self):
        from config.settings import _normalize_host

        self.assertEqual(
            _normalize_host("https://billing-software-2oxc.onrender.com/"),
            "billing-software-2oxc.onrender.com",
        )
        self.assertEqual(
            _normalize_host("  http://localhost:8000/api  "),
            "localhost:8000",
        )

    def test_admin_me_with_accept_html_returns_401_json_in_production(self):
        prod_rf = {
            **settings.REST_FRAMEWORK,
            "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
        }
        with (
            override_settings(DEBUG=False, REST_FRAMEWORK=prod_rf),
            patch.object(AdminMeAPIView, "renderer_classes", [JSONRenderer]),
        ):
            # Browser Accept header includes */* -> returns 401 JSON (never 500)
            resp = self.client.get(
                "/api/admin/auth/me/",
                HTTP_ACCEPT="text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            )
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
            self.assertEqual(resp["Content-Type"], "application/json")
            self.assertEqual(
                resp.json(),
                {"detail": "Authentication credentials were not provided."},
            )

            # Strict text/html without */* -> returns clean 406 JSON (never 500)
            strict_resp = self.client.get(
                "/api/admin/auth/me/",
                HTTP_ACCEPT="text/html",
            )
            self.assertEqual(strict_resp.status_code, status.HTTP_406_NOT_ACCEPTABLE)
            self.assertEqual(strict_resp["Content-Type"], "application/json")

    def test_mongo_timeout_settings_configured_below_gunicorn_worker_timeout(self):
        self.assertLessEqual(settings.MONGO_SERVER_SELECTION_TIMEOUT_MS, 5000)
        self.assertLessEqual(settings.MONGO_CONNECT_TIMEOUT_MS, 5000)
        self.assertLessEqual(settings.MONGO_SOCKET_TIMEOUT_MS, 10000)

    def test_record_platform_audit_logs_error_and_returns_none_on_mongodb_failure(self):
        with (
            patch(
                "config.audit_logger.PlatformAuditLog.save",
                side_effect=ServerSelectionTimeoutError(
                    "No primary available before timeout"
                ),
            ),
            self.assertLogs("config.audit_logger", level="ERROR") as captured,
        ):
            result = record_platform_audit(
                action="SUPER_ADMIN_BOOTSTRAPPED",
                entity_type="AdminBootstrap",
                entity_id="1",
                after={"username": "rootadmin"},
            )

        self.assertIsNone(result)
        log_output = "\n".join(captured.output)
        self.assertIn("SUPER_ADMIN_BOOTSTRAPPED", log_output)
        self.assertIn("ServerSelectionTimeoutError", log_output)

    def test_record_platform_audit_does_not_swallow_schema_validation_errors(self):
        with patch(
            "config.audit_logger.PlatformAuditLog.save",
            side_effect=MongoValidationError("invalid field"),
        ):
            with self.assertRaises(MongoValidationError):
                record_platform_audit(
                    action="SUPER_ADMIN_BOOTSTRAPPED",
                    entity_type="AdminBootstrap",
                    entity_id="1",
                )

    def test_bootstrap_and_login_succeed_when_mongo_audit_logging_times_out(self):
        env_vars = {
            "SUPERADMIN_BOOTSTRAP_SECRET": STRONG_BOOTSTRAP_SECRET,
            "SUPERADMIN_USERNAME": "resilient_admin",
            "SUPERADMIN_EMAIL": "resilient@company.com",
            "SUPERADMIN_PASSWORD": "StrongAdminPassword!987",
        }
        with (
            patch.dict(os.environ, env_vars),
            override_settings(MONGO_URI="mongodb://example.invalid:27017/billing_db"),
            patch(
                "config.audit_logger.PlatformAuditLog.save",
                side_effect=ServerSelectionTimeoutError("waiting for db.client.is_primary"),
            ),
            self.assertLogs("config.audit_logger", level="ERROR") as captured,
        ):
            resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {},
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            self.assertEqual(resp.data["user"]["username"], "resilient_admin")
            self.assertTrue(
                User.objects.filter(username="resilient_admin", is_superuser=True).exists()
            )
            self.assertTrue(SuperAdminBootstrapState.objects.filter(completed=True).exists())

            # Bootstrap remains permanently locked afterward
            dup_resp = self.client.post(
                "/api/admin/auth/bootstrap/",
                {},
                HTTP_X_BOOTSTRAP_SECRET=STRONG_BOOTSTRAP_SECRET,
                format="json",
            )
            self.assertEqual(dup_resp.status_code, status.HTTP_403_FORBIDDEN)

            # Super Admin login also succeeds cleanly when MongoDB audit save fails
            login_resp = self.client.post(
                "/api/admin/auth/login/",
                {"username": "resilient_admin", "password": "StrongAdminPassword!987"},
                format="json",
            )
            self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(login_resp.data["user"]["role"], "SUPER_ADMIN")

            me_resp = self.client.get(
                "/api/admin/auth/me/",
                HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}",
            )
            self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(me_resp.data["username"], "resilient_admin")

        self.assertGreaterEqual(len(captured.output), 2)
