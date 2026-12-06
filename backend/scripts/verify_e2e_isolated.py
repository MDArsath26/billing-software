"""
End-to-End Verification Script against an isolated test MongoDB database (kanakku_e2e_test_db)
and an isolated temporary SQLite database. Never touches production or dev databases.
"""
import base64
import os
import re
import socketserver
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

tmp_sqlite = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False)
tmp_sqlite.close()

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["MONGO_ENV"] = "local"
os.environ["MONGO_LOCAL_URI"] = "mongodb://localhost:27017/kanakku_e2e_test_db"
os.environ["DATABASE_URL"] = f"sqlite:///{tmp_sqlite.name}"
os.environ["EMAIL_BACKEND"] = "django.core.mail.backends.locmem.EmailBackend"
os.environ["DEBUG"] = "True"

import django  # noqa: E402
from django.conf import settings  # noqa: E402

django.setup()
if "testserver" not in settings.ALLOWED_HOSTS:
    settings.ALLOWED_HOSTS.append("testserver")

from django.core import mail  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from mongoengine.connection import get_db  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from accounts.services.onboarding import process_trial_expiries  # noqa: E402
from products.models import ProductVariant, StockMovement  # noqa: E402
from tenants.models import PlatformConfig, Store  # noqa: E402

User = get_user_model()


class _E2ESmtpHandler(socketserver.StreamRequestHandler):
    def handle(self):
        server = self.server
        self.wfile.write(b"220 kanakku-e2e.local ESMTP Ready\r\n")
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
                self.wfile.write(b"250-kanakku-e2e.local\r\n250 AUTH PLAIN LOGIN\r\n")
            elif upper.startswith("AUTH PLAIN"):
                parts = text.split(" ", 2)
                b64_cred = parts[2] if len(parts) == 3 else ""
                if not b64_cred:
                    self.wfile.write(b"334 \r\n")
                    b64_cred = self.rfile.readline().decode("utf-8", errors="replace").strip()
                raw = base64.b64decode(b64_cred).decode("utf-8", errors="replace").split("\x00")
                if len(raw) >= 3 and raw[1] == server.username and raw[2] == server.password:
                    authenticated = True
                    self.wfile.write(b"235 2.7.0 Authentication successful\r\n")
                else:
                    self.wfile.write(b"535 5.7.8 Authentication failed\r\n")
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
                lines = []
                while True:
                    d = self.rfile.readline()
                    if not d or d in (b".\r\n", b".\n"):
                        break
                    lines.append(d.decode("utf-8", errors="replace"))
                server.messages.append({"mail_from": mail_from, "rcpt_to": rcpt_to, "raw": "".join(lines)})
                self.wfile.write(b"250 2.0.0 OK queued\r\n")
            elif upper == "QUIT":
                self.wfile.write(b"221 Bye\r\n")
                break
            else:
                self.wfile.write(b"250 OK\r\n")


class _E2ESmtpServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, username: str, password: str):
        super().__init__(("127.0.0.1", 0), _E2ESmtpHandler)
        self.username = username
        self.password = password
        self.messages = []


def run_e2e():
    db = get_db()
    # Clean isolated E2E test DB before starting
    db.client.drop_database("kanakku_e2e_test_db")

    call_command("migrate", verbosity=0)
    # Seed baseline plans
    seed_plans_path = BASE_DIR / "scripts" / "seed_plans.py"
    exec(seed_plans_path.read_text(), {"__name__": "__main__", "__file__": str(seed_plans_path)})

    # Create Super Admin first while default PlatformConfig has allow_new_registrations=False
    sa = User.objects.create_superuser("e2e_superadmin", "sa@kanakku.in", "SuperAdminPass!2026")

    client = APIClient()

    # 1. Verify initial paused / unconfigured state matches production symptoms
    assert client.get("/api/health/").status_code == 200
    assert client.get("/api/health/ready/").status_code == 200
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST_USER = ""
    settings.EMAIL_HOST_PASSWORD = ""
    cfg_paused = client.get("/api/auth/onboarding/config/")
    assert cfg_paused.status_code == 200
    assert cfg_paused.data["registration_enabled"] is False
    assert cfg_paused.data["channels"]["email_otp"] is False
    assert (
        client.post(
            "/api/auth/register/",
            {"channel": "EMAIL", "email": "fail503@kanakkutest.in", "password": "OwnerStrongPassword!2026", "full_name": "Fail Check"},
            format="json",
        ).status_code
        == 503
    )

    # 2. Authenticate as Super Admin & enable allow_new_registrations via intended admin endpoint
    sa_client = APIClient()
    sa_login = sa_client.post(
        "/api/admin/auth/login/",
        {"username": "sa@kanakku.in", "password": "SuperAdminPass!2026"},
        format="json",
    )
    assert sa_login.status_code == 200, sa_login.data
    sa_client.credentials(HTTP_AUTHORIZATION=f"Bearer {sa_login.data['access']}")
    settings_put = sa_client.put(
        "/api/admin/settings/platform/",
        {"allow_new_registrations": True},
        format="json",
    )
    assert settings_put.status_code == 200 and settings_put.data["allow_new_registrations"] is True

    # 3. Configure & validate real TCP SMTP delivery
    smtp = _E2ESmtpServer(username="mailer@kanakkutest.in", password="smtp-e2e-password")
    smtp_thread = threading.Thread(target=smtp.serve_forever, daemon=True)
    smtp_thread.start()
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = "127.0.0.1"
    settings.EMAIL_PORT = smtp.server_address[1]
    settings.EMAIL_USE_TLS = False
    settings.EMAIL_USE_SSL = False
    settings.EMAIL_HOST_USER = "mailer@kanakkutest.in"
    settings.EMAIL_HOST_PASSWORD = "smtp-e2e-password"
    settings.DEFAULT_FROM_EMAIL = "Kanakku <mailer@kanakkutest.in>"

    try:
        call_command("verify_smtp", "--connect", verbosity=0)

        cfg_res = client.get("/api/auth/onboarding/config/")
        assert cfg_res.status_code == 200
        assert cfg_res.data["registration_enabled"] is True
        assert cfg_res.data["channels"]["email_otp"] is True

        # 4. Public registration + real SMTP OTP delivery + invalid OTP + valid OTP verification
        reg_res = client.post(
            "/api/auth/register/",
            {
                "channel": "EMAIL",
                "email": "aravind@kanakkutest.in",
                "password": "OwnerStrongPassword!2026",
                "full_name": "Aravind Silks",
            },
            format="json",
        )
        assert reg_res.status_code == 202, reg_res.data
        assert len(smtp.messages) == 1
        otp = re.search(r"\b(\d{6})\b", smtp.messages[-1]["raw"]).group(1)

        bad_otp_res = client.post(
            "/api/auth/verify/",
            {"channel": "EMAIL", "target": "aravind@kanakkutest.in", "otp": "000000"},
            format="json",
        )
        assert bad_otp_res.status_code == 400

        ver_res = client.post(
            "/api/auth/verify/",
            {"channel": "EMAIL", "target": "aravind@kanakkutest.in", "otp": otp},
            format="json",
        )
        assert ver_res.status_code == 200, ver_res.data
        assert ver_res.data["user"]["requires_shop_setup"] is True
        owner_token = ver_res.data["access"]

        # Duplicate verified email is blocked with 409
        dup_reg = client.post(
            "/api/auth/register/",
            {
                "channel": "EMAIL",
                "email": "aravind@kanakkutest.in",
                "password": "OwnerStrongPassword!2026",
                "full_name": "Duplicate Test",
            },
            format="json",
        )
        assert dup_reg.status_code == 409
    except Exception:
        smtp.shutdown()
        smtp.server_close()
        raise

    # 3. Autopilot Shop Setup + Idempotency + 14-day Trial
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {owner_token}")
    setup_payload = {
        "name": "Aravind Menswear",
        "slug": "aravind-menswear",
        "owner_name": "Aravind Kumar",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "gst_enabled": True,
        "gstin": "33ABCDE1234F1Z5",
        "tax_inclusive": False,
    }
    shop_res = client.post(
        "/api/onboarding/shop/",
        setup_payload,
        HTTP_IDEMPOTENCY_KEY="setup-key-1",
        format="json",
    )
    assert shop_res.status_code == 201, shop_res.data
    assert shop_res.data["trial_activated"] is True
    assert shop_res.data["shop"]["status"] == "TRIAL"
    shop_a_id = shop_res.data["shop"]["id"]
    owner_token = shop_res.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {owner_token}", HTTP_X_TENANT_ID=shop_a_id)

    # Idempotent replay returns same shop without error or duplicate
    replay_setup = client.post(
        "/api/onboarding/shop/",
        setup_payload,
        HTTP_IDEMPOTENCY_KEY="setup-key-1",
        format="json",
    )
    assert replay_setup.status_code == 201 and replay_setup.data["shop"]["id"] == shop_a_id

    # 4. Super Admin Directory shows self-registered shop; manual POST retired (405)
    sa_client = APIClient()
    sa_login = sa_client.post(
        "/api/admin/auth/login/",
        {"username": "sa@kanakku.in", "password": "SuperAdminPass!2026"},
        format="json",
    )
    assert sa_login.status_code == 200
    sa_client.credentials(HTTP_AUTHORIZATION=f"Bearer {sa_login.data['access']}")
    assert sa_client.post("/api/admin/shops/", {"name": "Blocked"}, format="json").status_code == 405
    dir_res = sa_client.get("/api/admin/shops/?search=aravind-menswear")
    assert dir_res.status_code == 200 and dir_res.data["pagination"]["total"] == 1

    # 5. Categories & Clothing Variants
    cat_res = client.post("/api/products/categories/", {"name": "Shirts"}, format="json")
    assert cat_res.status_code == 201
    cat_id = cat_res.data["id"]

    prod_res = client.post(
        "/api/products/",
        {
            "name": "Linen Formal Shirt",
            "sku": "LFS-001",
            "category_id": cat_id,
            "cost_price": "500.00",
            "selling_price": "1000.00",
            "gst_rate": "12.00",
            "has_variants": True,
            "variants": [
                {
                    "size": "M",
                    "colour": "Navy",
                    "sku": "LFS-001-M-NVY",
                    "cost_price": "500.00",
                    "selling_price": "1000.00",
                    "stock_qty": 10,
                },
                {
                    "size": "L",
                    "colour": "White",
                    "sku": "LFS-001-L-WHT",
                    "cost_price": "500.00",
                    "selling_price": "1000.00",
                    "stock_qty": 5,
                },
            ],
        },
        format="json",
    )
    assert prod_res.status_code == 201, prod_res.data
    prod_id = prod_res.data["id"]
    var_m_id = prod_res.data["variants"][0]["id"]
    assert prod_res.data["stock_qty"] == 15

    # Category deletion blocked while product depends on it
    assert client.delete(f"/api/products/categories/{cat_id}/").status_code == 400

    # 6. Inventory Adjustment + Ledger
    adj_res = client.post(
        "/api/products/inventory/adjust/",
        {
            "product_id": prod_id,
            "variant_id": var_m_id,
            "movement_type": "PURCHASE",
            "quantity_delta": 5,
            "reason": "New supplier batch",
        },
        format="json",
    )
    assert adj_res.status_code == 201 and adj_res.data["after_qty"] == 15

    # 7. POS Checkout + Atomic Decrement + Sequential FY Invoice + Idempotency + GST
    cust_res = client.post(
        "/api/customers/",
        {"name": "Ramesh", "phone": "9876543210"},
        format="json",
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.data["id"]

    inv_payload = {
        "customer_id": cust_id,
        "customer_name": "Ramesh",
        "customer_phone": "9876543210",
        "payment_method": "UPI",
        "items": [{"product_id": prod_id, "variant_id": var_m_id, "qty": 3}],
    }
    inv_res = client.post(
        "/api/invoices/",
        inv_payload,
        HTTP_IDEMPOTENCY_KEY="pos-bill-1",
        format="json",
    )
    assert inv_res.status_code == 201, inv_res.data
    assert inv_res.data["invoice_no"].endswith("/0001")
    assert inv_res.data["subtotal"] == "3000.00"
    assert inv_res.data["tax_amount"] == "360.00"
    assert inv_res.data["cgst_amount"] == "180.00"
    assert inv_res.data["sgst_amount"] == "180.00"
    assert inv_res.data["total"] == "3360.00"
    inv_id = inv_res.data["id"]

    # Idempotent retry does NOT create second invoice or deduct stock again
    inv_replay = client.post(
        "/api/invoices/",
        inv_payload,
        HTTP_IDEMPOTENCY_KEY="pos-bill-1",
        format="json",
    )
    assert inv_replay.status_code == 201 and inv_replay.data["id"] == inv_id
    from config.tenant_context import tenant_scope

    with tenant_scope(shop_a_id):
        assert ProductVariant.objects.get(id=var_m_id).stock_qty == 12

    # Insufficient stock rejected atomically
    oversell = client.post(
        "/api/invoices/",
        {"items": [{"product_id": prod_id, "variant_id": var_m_id, "qty": 999}]},
        format="json",
    )
    assert oversell.status_code == 400

    # 8. Partial Return + Restock + Credit Note
    ret_res = client.post(
        f"/api/invoices/{inv_id}/returns/",
        {
            "reason": "Size too loose",
            "refund_method": "CASH",
            "items": [{"product_id": prod_id, "variant_id": var_m_id, "qty": 1, "restock": True}],
        },
        format="json",
    )
    assert ret_res.status_code == 201, ret_res.data
    assert ret_res.data["invoice"]["status"] == "PARTIALLY_RETURNED"
    assert ret_res.data["credit_note"]["return_no"].startswith("CN/")
    with tenant_scope(shop_a_id):
        assert ProductVariant.objects.get(id=var_m_id).stock_qty == 13

    # 9. Staff RBAC + Tenant Isolation (Shop B)
    staff_res = client.post(
        "/api/staff/",
        {
            "full_name": "Counter Cashier",
            "email": "cashier@kanakkutest.in",
            "role": "CASHIER",
            "password": "CashierStrong!2026",
        },
        format="json",
    )
    assert staff_res.status_code == 201, staff_res.data

    cashier_client = APIClient()
    c_login = cashier_client.post(
        "/api/auth/login/",
        {"username": "cashier@kanakkutest.in", "password": "CashierStrong!2026"},
        format="json",
    )
    assert c_login.status_code == 200
    cashier_client.credentials(HTTP_AUTHORIZATION=f"Bearer {c_login.data['access']}")
    assert cashier_client.get("/api/reports/profit/").status_code == 403
    assert cashier_client.post("/api/products/", {"name": "X", "sku": "X", "cost_price": 1, "selling_price": 2}, format="json").status_code == 403

    # Shop B registration & cross-tenant isolation
    try:
        reg_b = client.post(
            "/api/auth/register/",
            {"channel": "EMAIL", "email": "shopb@kanakkutest.in", "password": "ShopBStrong!2026", "full_name": "Shop B"},
            format="json",
        )
        assert reg_b.status_code == 202
        otp_b = re.search(r"\b(\d{6})\b", smtp.messages[-1]["raw"]).group(1)
        ver_b = client.post("/api/auth/verify/", {"channel": "EMAIL", "target": "shopb@kanakkutest.in", "otp": otp_b}, format="json")
        b_client = APIClient()
        b_client.credentials(HTTP_AUTHORIZATION=f"Bearer {ver_b.data['access']}")
        shop_b_res = b_client.post("/api/onboarding/shop/", {"name": "Shop B Boutique", "city": "Madurai"}, format="json")
        assert shop_b_res.status_code == 201
        b_client.credentials(HTTP_AUTHORIZATION=f"Bearer {shop_b_res.data['access']}")

        # Same SKU in Shop B succeeds (compound index), cross-tenant access fails (404 / 403)
        assert b_client.post(
            "/api/products/",
            {"name": "B Shirt", "sku": "LFS-001", "cost_price": 200, "selling_price": 500, "stock_qty": 2},
            format="json",
        ).status_code == 201
        assert b_client.get(f"/api/products/{prod_id}/").status_code == 404
        assert b_client.get(f"/api/invoices/{inv_id}/").status_code == 404
        assert b_client.get("/api/products/", HTTP_X_TENANT_ID=shop_a_id).status_code == 403

        # 10. Reports, Data Export, Support Ticket & Automated Trial Expiry
        assert client.get("/api/reports/dashboard/").status_code == 200
        profit_res = client.get("/api/reports/profit/")
        assert profit_res.status_code == 200 and profit_res.data["gross_profit"] == 2000.0
        assert client.get("/api/reports/sales/export/").status_code == 200
        assert client.get("/api/support/export-bundle/").status_code == 200

        ticket_res = client.post(
            "/api/support/requests/",
            {"request_type": "SUPPORT", "subject": "Thermal printer setup", "message": "Need 80mm help"},
            format="json",
        )
        assert ticket_res.status_code == 201
        assert sa_client.get("/api/admin/support-tickets/").status_code == 200

        # Simulate trial expiry
        store_a = Store.objects.get(id=shop_a_id)
        store_a.plan_expires_at = datetime.utcnow() - timedelta(hours=1)
        store_a.save()
        exp_summary = process_trial_expiries()
        assert exp_summary["expired"] == 1
        store_a.reload()
        assert store_a.status == "EXPIRED"
    finally:
        smtp.shutdown()
        smtp.server_close()

    # Cleanup isolated E2E test DBs
    db.client.drop_database("kanakku_e2e_test_db")
    try:
        os.unlink(tmp_sqlite.name)
    except OSError:
        pass

    print("ALL_E2E_FLOWS_PASSED")


if __name__ == "__main__":
    run_e2e()
