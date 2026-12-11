from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import StoreProfile
from accounts.permissions import (
    CanExportReports,
    CanViewProfitReports,
    IsStoreMember,
)
from config.audit_logger import record_platform_audit
from config.csv_utils import stream_csv_response
from customers.models import Customer
from products.models import Product
from sales.models import Invoice, InvoiceReturn


def _parse_date_range(request, default_days: int = 30):
    start_str = request.query_params.get("start_date")
    end_str = request.query_params.get("end_date")
    days_str = request.query_params.get("days")

    if days_str:
        try:
            d = max(1, min(int(days_str), 365))
            start_dt = datetime.utcnow() - timedelta(days=d)
            end_dt = datetime.utcnow() + timedelta(days=1)
            return start_dt, end_dt
        except ValueError:
            pass

    start_dt = (
        datetime.strptime(start_str, "%Y-%m-%d")
        if start_str
        else datetime.utcnow() - timedelta(days=default_days)
    )
    end_dt = (
        (datetime.strptime(end_str, "%Y-%m-%d") + timedelta(days=1))
        if end_str
        else datetime.utcnow() + timedelta(days=1)
    )
    return start_dt, end_dt


class DashboardStatsAPIView(APIView):
    permission_classes = [IsAuthenticated, IsStoreMember]

    def get(self, request):
        store_id = str(request.tenant.id)
        profile = StoreProfile.objects(store_id=store_id).first()
        threshold = int(
            profile.low_stock_threshold
            if profile and profile.low_stock_threshold is not None
            else 5
        )

        active_invoices_qs = Invoice.objects.filter(status__ne="CANCELLED")
        total_invoices = active_invoices_qs.count()
        total_products = Product.objects(is_active=True).count()
        total_revenue = sum(float(inv.total or 0) for inv in active_invoices_qs.only("total"))

        low_stock_products = Product.objects.filter(
            is_active=True, stock_qty__lt=threshold
        ).only("name", "sku", "stock_qty")
        low_stock_data = [
            {"id": str(p.id), "name": p.name, "sku": p.sku, "stock_qty": p.stock_qty}
            for p in low_stock_products
        ]

        days_param = 7
        try:
            if request.query_params.get("days"):
                days_param = max(1, min(int(request.query_params.get("days")), 90))
        except ValueError:
            days_param = 7

        tz_name = getattr(request.tenant, "time_zone", None) or "Asia/Kolkata"
        try:
            store_tz = ZoneInfo(tz_name)
        except Exception:
            store_tz = timezone.utc

        now_local = datetime.now(timezone.utc).astimezone(store_tz)
        today = now_local.date()
        today_start_local = datetime.combine(today, datetime.min.time(), tzinfo=store_tz)
        today_end_local = today_start_local + timedelta(days=1)
        today_start_utc = today_start_local.astimezone(timezone.utc).replace(tzinfo=None)
        today_end_utc = today_end_local.astimezone(timezone.utc).replace(tzinfo=None)

        today_invoices_list = list(
            active_invoices_qs.filter(
                created_at__gte=today_start_utc,
                created_at__lt=today_end_utc,
            ).only("total")
        )
        today_gross_sales = sum(float(inv.total or 0) for inv in today_invoices_list)
        today_refunds = sum(
            float(r.total_refund or 0)
            for r in InvoiceReturn.objects.filter(
                created_at__gte=today_start_utc,
                created_at__lt=today_end_utc,
            ).only("total_refund")
        )
        today_sales = round(max(0.0, today_gross_sales - today_refunds), 2)
        today_invoices_count = len(today_invoices_list)

        start_date = today - timedelta(days=days_param - 1)
        start_dt = (
            datetime.combine(start_date, datetime.min.time(), tzinfo=store_tz)
            .astimezone(timezone.utc)
            .replace(tzinfo=None)
        )

        recent_invoices = active_invoices_qs.filter(created_at__gte=start_dt).only(
            "created_at", "total"
        )
        daily_map = defaultdict(float)
        for i in range(days_param):
            d = start_date + timedelta(days=i)
            daily_map[d.strftime("%Y-%m-%d")] = 0.0

        for inv in recent_invoices:
            if not inv.created_at:
                continue
            inv_utc = (
                inv.created_at.replace(tzinfo=timezone.utc)
                if inv.created_at.tzinfo is None
                else inv.created_at.astimezone(timezone.utc)
            )
            date_str = inv_utc.astimezone(store_tz).date().strftime("%Y-%m-%d")
            if date_str in daily_map:
                daily_map[date_str] += float(inv.total or 0)

        daily_sales_data = [{"date": k, "revenue": round(v, 2)} for k, v in daily_map.items()]
        daily_sales_data.sort(key=lambda x: x["date"])

        total_customers = Customer.objects.count()
        recent_invoices_qs = Invoice.objects.order_by("-created_at")[:5]
        recent_invoices_data = [
            {
                "id": str(inv.id),
                "invoice_no": inv.invoice_no,
                "status": getattr(inv, "status", "COMPLETED"),
                "customer_name": inv.customer_name or "Walk-in",
                "total": float(inv.total or 0),
                "created_at": inv.created_at.isoformat() if inv.created_at else None,
            }
            for inv in recent_invoices_qs
        ]

        return Response(
            {
                "today_sales": today_sales,
                "today_invoices": today_invoices_count,
                "today_date": today.strftime("%Y-%m-%d"),
                "total_invoices": total_invoices,
                "total_products": total_products,
                "total_revenue": round(total_revenue, 2),
                "total_customers": total_customers,
                "low_stock_threshold": threshold,
                "low_stock_products": low_stock_data,
                "daily_sales": daily_sales_data,
                "recent_invoices": recent_invoices_data,
            },
            status=status.HTTP_200_OK,
        )


def _compute_sales_report(request):
    try:
        start_dt, end_dt = _parse_date_range(request, default_days=30)
    except ValueError:
        return None, Response(
            {"detail": "Invalid date format. Use YYYY-MM-DD."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    query = Invoice.objects.filter(
        status__ne="CANCELLED", created_at__gte=start_dt, created_at__lt=end_dt
    )

    total_sales = 0.0
    total_tax = 0.0
    invoice_count = 0
    daily_data = defaultdict(lambda: {"sales": 0.0, "tax": 0.0, "count": 0})
    payment_breakdown = defaultdict(lambda: {"method": "", "amount": 0.0, "count": 0})
    product_breakdown = defaultdict(lambda: {"name": "", "sku": "", "qty": 0, "revenue": 0.0})

    for inv in query:
        inv_total = float(inv.total or 0)
        inv_tax = float(inv.tax_amount or 0)
        total_sales += inv_total
        total_tax += inv_tax
        invoice_count += 1

        date_key = inv.created_at.date().strftime("%Y-%m-%d")
        daily_data[date_key]["sales"] += inv_total
        daily_data[date_key]["tax"] += inv_tax
        daily_data[date_key]["count"] += 1

        pm = inv.payment_method or "CASH"
        payment_breakdown[pm]["method"] = pm
        payment_breakdown[pm]["amount"] += inv_total
        payment_breakdown[pm]["count"] += 1

        for item in inv.items:
            p_key = item.sku
            product_breakdown[p_key]["name"] = item.name
            product_breakdown[p_key]["sku"] = item.sku
            product_breakdown[p_key]["qty"] += int(item.qty)
            product_breakdown[p_key]["revenue"] += float(item.line_total or 0)

    returns_qs = InvoiceReturn.objects.filter(created_at__gte=start_dt, created_at__lt=end_dt)
    total_refunds = sum(float(r.total_refund or 0) for r in returns_qs)

    chart_data = [{"date": k, **v} for k, v in daily_data.items()]
    chart_data.sort(key=lambda x: x["date"])

    top_products = sorted(
        product_breakdown.values(), key=lambda x: x["revenue"], reverse=True
    )[:20]

    return {
        "total_sales": round(total_sales, 2),
        "total_refunds": round(total_refunds, 2),
        "net_sales": round(max(0.0, total_sales - total_refunds), 2),
        "total_tax": round(total_tax, 2),
        "invoice_count": invoice_count,
        "chart_data": chart_data,
        "payment_methods": list(payment_breakdown.values()),
        "top_products": top_products,
    }, None


class SalesReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsStoreMember]

    def get(self, request):
        data, err = _compute_sales_report(request)
        if err is not None:
            return err
        return Response(data)


class SalesReportExportAPIView(APIView):
    permission_classes = [IsAuthenticated, CanExportReports]

    def get(self, request):
        data, err = _compute_sales_report(request)
        if err is not None:
            return err
        chart = data["chart_data"]
        record_platform_audit(
            action="REPORT_SALES_EXPORTED",
            entity_type="Report",
            entity_id="sales",
            store_id=str(request.tenant.id),
            after={"rows": len(chart)},
            request=request,
        )
        return stream_csv_response(
            "sales_report.csv",
            ["Date", "Invoice Count", "Total Sales (INR)", "Tax Collected (INR)"],
            (
                [
                    row["date"],
                    row["count"],
                    Decimal(f"{row['sales']:.2f}"),
                    Decimal(f"{row['tax']:.2f}"),
                ]
                for row in chart
            ),
        )


def _compute_inventory_report(request):
    low_stock_only = request.query_params.get("low_stock") == "true"
    hide_cost = getattr(request, "tenant_role", "CASHIER") == "CASHIER"

    store_id = str(request.tenant.id)
    profile = StoreProfile.objects(store_id=store_id).first()
    threshold = int(
        profile.low_stock_threshold
        if profile and profile.low_stock_threshold is not None
        else 5
    )

    query = Product.objects.filter(is_active=True)
    if low_stock_only:
        query = query.filter(stock_qty__lt=threshold)

    products = []
    total_cost_value = 0.0
    total_sales_value = 0.0

    for p in query:
        cost_val = float(p.cost_price) * p.stock_qty
        sales_val = float(p.selling_price) * p.stock_qty
        total_cost_value += cost_val
        total_sales_value += sales_val

        row = {
            "id": str(p.id),
            "name": p.name,
            "sku": p.sku,
            "stock_qty": p.stock_qty,
            "selling_price": float(p.selling_price),
            "total_sales": round(sales_val, 2),
        }
        if not hide_cost:
            row["cost_price"] = float(p.cost_price)
            row["total_cost"] = round(cost_val, 2)
        products.append(row)

    payload = {
        "total_sales_value": round(total_sales_value, 2),
        "product_count": len(products),
        "low_stock_threshold": threshold,
        "products": products,
    }
    if not hide_cost:
        payload["total_cost_value"] = round(total_cost_value, 2)
    return payload


class InventoryReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsStoreMember]

    def get(self, request):
        return Response(_compute_inventory_report(request))


class InventoryReportExportAPIView(APIView):
    permission_classes = [IsAuthenticated, CanExportReports]

    def get(self, request):
        data = _compute_inventory_report(request)
        products = data["products"]
        record_platform_audit(
            action="REPORT_INVENTORY_EXPORTED",
            entity_type="Report",
            entity_id="inventory",
            store_id=str(request.tenant.id),
            after={"rows": len(products)},
            request=request,
        )
        return stream_csv_response(
            "inventory_report.csv",
            [
                "Product",
                "SKU",
                "Stock Qty",
                "Cost Price (INR)",
                "Selling Price (INR)",
                "Total Cost Value (INR)",
                "Potential Sales Value (INR)",
            ],
            (
                [
                    p["name"],
                    p["sku"],
                    p["stock_qty"],
                    Decimal(f"{p.get('cost_price', 0):.2f}"),
                    Decimal(f"{p['selling_price']:.2f}"),
                    Decimal(f"{p.get('total_cost', 0):.2f}"),
                    Decimal(f"{p['total_sales']:.2f}"),
                ]
                for p in products
            ),
        )


def _compute_profit_report(request):
    try:
        start_date, end_date_limit = _parse_date_range(request, default_days=30)
    except ValueError:
        return None, Response(
            {"detail": "Invalid date format. Use YYYY-MM-DD."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    invoices = Invoice.objects.filter(
        status__ne="CANCELLED",
        created_at__gte=start_date,
        created_at__lt=end_date_limit,
    )
    products_fallback = {str(p.id): float(p.cost_price) for p in Product.objects.all()}

    total_sales = 0.0
    total_cost = 0.0
    total_tax = 0.0
    daily_profit = defaultdict(lambda: {"sales": 0.0, "cost": 0.0, "profit": 0.0})

    for inv in invoices:
        inv_sales = float(inv.subtotal or 0)
        inv_cost = 0.0
        for item in inv.items:
            net_qty = max(0, int(item.qty) - int(getattr(item, "returned_qty", 0) or 0))
            snapshot_cost = float(getattr(item, "cost_price", 0) or 0)
            unit_cost = snapshot_cost if snapshot_cost > 0 else products_fallback.get(item.product_id, 0.0)
            inv_cost += unit_cost * net_qty

        inv_profit = inv_sales - inv_cost
        total_sales += inv_sales
        total_cost += inv_cost
        total_tax += float(inv.tax_amount or 0)

        date_key = inv.created_at.date().strftime("%Y-%m-%d")
        daily_profit[date_key]["sales"] += inv_sales
        daily_profit[date_key]["cost"] += inv_cost
        daily_profit[date_key]["profit"] += inv_profit

    chart_data = [{"date": k, **v} for k, v in daily_profit.items()]
    chart_data.sort(key=lambda x: x["date"])

    return {
        "total_sales": round(total_sales, 2),
        "total_cost": round(total_cost, 2),
        "gross_profit": round(total_sales - total_cost, 2),
        "total_tax": round(total_tax, 2),
        "chart_data": chart_data,
    }, None


class ProfitReportAPIView(APIView):
    permission_classes = [IsAuthenticated, CanViewProfitReports]

    def get(self, request):
        data, err = _compute_profit_report(request)
        if err is not None:
            return err
        return Response(data)


class ProfitReportExportAPIView(APIView):
    permission_classes = [IsAuthenticated, CanExportReports]

    def get(self, request):
        data, err = _compute_profit_report(request)
        if err is not None:
            return err
        chart = data["chart_data"]
        record_platform_audit(
            action="REPORT_PROFIT_EXPORTED",
            entity_type="Report",
            entity_id="profit",
            store_id=str(request.tenant.id),
            after={"rows": len(chart)},
            request=request,
        )
        return stream_csv_response(
            "profit_report.csv",
            ["Date", "Net Sales (INR)", "COGS (INR)", "Gross Profit (INR)"],
            (
                [
                    row["date"],
                    Decimal(f"{row['sales']:.2f}"),
                    Decimal(f"{row['cost']:.2f}"),
                    Decimal(f"{row['profit']:.2f}"),
                ]
                for row in chart
            ),
        )
