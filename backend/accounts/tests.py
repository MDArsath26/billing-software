import os
from io import StringIO
from unittest.mock import patch

import jwt
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from accounts.models import SuperAdminBootstrapState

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

    def test_public_registration_endpoint_does_not_exist(self):
        for path in ("/api/auth/register/", "/api/auth/signup/", "/api/admin/auth/register/"):
            resp = self.client.post(path, {}, format="json")
            self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
