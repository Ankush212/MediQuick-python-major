"""Analytics API views backed by real ORM / SQL queries."""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from django.db import connection
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from batches.models import Batch
from customers.models import Customer
from etl.models import Holiday
from medicines.models import Medicine
from orders.models import Order, OrderItem
from prescriptions.models import Prescription


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    today = date.today()
    first_of_month = today.replace(day=1)
    monthly_revenue = (
        Order.objects.filter(
            placed_at__date__gte=first_of_month,
            status__in=["Confirmed", "Processing", "Packed", "Shipped",
                        "Delivered"],
        ).aggregate(s=Sum("total"))["s"] or Decimal("0")
    )
    # Low stock: medicines whose summed batch qty <= min_stock_level
    low_stock_ids = []
    for med in Medicine.objects.annotate(stock=Sum("batches__quantity")):
        if (med.stock or 0) <= med.min_stock_level:
            low_stock_ids.append(med.id)

    monthly_sales_qs = (
        Order.objects.filter(status__in=["Confirmed", "Processing", "Packed",
                                         "Shipped", "Delivered"])
        .annotate(month=TruncMonth("placed_at"))
        .values("month")
        .annotate(revenue=Sum("total"), orders=Count("id"))
        .order_by("month")
    )
    monthly_sales = list(monthly_sales_qs)[-12:]
    by_status = dict(
        Order.objects.values_list("status").annotate(c=Count("id"))
        .values_list("status", "c")
    )
    by_category = list(
        Medicine.objects.values("category__name")
        .annotate(count=Count("id")).order_by("-count")[:10]
    )
    rx_stats = dict(
        Prescription.objects.values_list("status").annotate(c=Count("id"))
        .values_list("status", "c")
    )

    recent_orders = Order.objects.select_related("customer")[:8]
    recent_customers = Customer.objects.order_by("-created_at")[:8]
    recent_medicines = Medicine.objects.order_by("-created_at")[:8]
    expiry_alerts = Batch.objects.filter(
        expiry_date__isnull=False,
        expiry_date__lte=today + timedelta(days=60),
    ).select_related("medicine")[:8]

    # Stock availability buckets
    in_stock = out_stock = 0
    for med in Medicine.objects.annotate(stock=Sum("batches__quantity")):
        if (med.stock or 0) > 0:
            in_stock += 1
        else:
            out_stock += 1

    return Response({
        "total_medicines": Medicine.objects.count(),
        "total_batches": Batch.objects.count(),
        "total_customers": Customer.objects.count(),
        "total_orders": Order.objects.count(),
        "monthly_revenue": str(monthly_revenue),
        "pending_orders": Order.objects.filter(status="Pending").count(),
        "low_stock_medicines": len(low_stock_ids),
        "expiring_medicines": Batch.objects.filter(
            expiry_date__isnull=False, expiry_date__gte=today,
            expiry_date__lte=today + timedelta(days=30),
            quantity__gt=0).count(),
        "expired_batches": Batch.objects.filter(
            expiry_date__lt=today).count(),
        "prescription_stats": rx_stats,
        "monthly_sales": [
            {"month": p["month"].strftime("%Y-%m") if p["month"] else None,
             "revenue": str(p["revenue"] or 0), "orders": p["orders"]}
            for p in monthly_sales
        ],
        "orders_by_status": by_status,
        "category_distribution": by_category,
        "stock_availability": {"in_stock": in_stock, "out_of_stock": out_stock},
        "recent_orders": [
            {"id": o.id, "order_number": o.order_number,
             "customer": o.customer.name, "status": o.status,
             "total": str(o.total), "placed_at": o.placed_at}
            for o in recent_orders
        ],
        "recent_customers": [
            {"id": c.id, "name": c.name, "city": c.city,
             "created_at": c.created_at} for c in recent_customers
        ],
        "recent_medicines": [
            {"id": m.id, "name": m.name, "category": m.category.name}
            for m in recent_medicines
        ],
        "recent_expiry_alerts": [
            {"id": b.id, "batch_number": b.batch_number,
             "medicine": b.medicine.name, "expiry_date": b.expiry_date,
             "expiry_status": b.expiry_status}
            for b in expiry_alerts
        ],
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def sales(request):
    qs = Order.objects.exclude(status="Cancelled")
    date_from = request.query_params.get("date_from")
    date_to = request.query_params.get("date_to")
    if date_from:
        qs = qs.filter(placed_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(placed_at__date__lte=date_to)
    monthly = list(
        qs.annotate(month=TruncMonth("placed_at")).values("month")
        .annotate(revenue=Sum("total"), orders=Count("id"))
        .order_by("month")
    )
    revenue_by_category = list(
        OrderItem.objects.filter(order__in=qs.values("id"))
        .values("medicine__category__name")
        .annotate(revenue=Sum("total_price"), qty=Sum("quantity"))
        .order_by("-revenue")
    )
    top_medicines = list(
        OrderItem.objects.filter(order__in=qs.values("id"))
        .values("medicine__name")
        .annotate(qty=Sum("quantity"), revenue=Sum("total_price"))
        .order_by("-qty")[:15]
    )
    return Response({
        "monthly_sales": [
            {"month": p["month"].strftime("%Y-%m") if p["month"] else None,
             "revenue": str(p["revenue"] or 0), "orders": p["orders"]}
            for p in monthly
        ],
        "revenue_by_category": [
            {"category": r["medicine__category__name"],
             "revenue": str(r["revenue"] or 0), "qty": r["qty"] or 0}
            for r in revenue_by_category
        ],
        "top_medicines": [
            {"name": t["medicine__name"], "qty": t["qty"] or 0,
             "revenue": str(t["revenue"] or 0)} for t in top_medicines
        ],
        "total_revenue": str(qs.aggregate(s=Sum("total"))["s"] or 0),
        "total_orders": qs.count(),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def inventory(request):
    batches = Batch.objects.select_related("medicine")
    total_units = sum(b.quantity for b in batches)
    stock_value_sell = sum(
        (b.quantity * (b.selling_price or Decimal("0"))) for b in batches)
    stock_value_cost = sum(
        (b.quantity * (b.purchase_price or Decimal("0"))) for b in batches)
    low = []
    for med in Medicine.objects.annotate(stock=Sum("batches__quantity")):
        if (med.stock or 0) <= med.min_stock_level:
            low.append({"id": med.id, "name": med.name,
                        "stock": med.stock or 0,
                        "min_stock_level": med.min_stock_level})
    return Response({
        "total_batches": batches.count(),
        "total_units": total_units,
        "stock_value_at_selling_price": str(stock_value_sell),
        "stock_value_at_purchase_price": str(stock_value_cost),
        "low_stock_medicines": low[:50],
        "low_stock_count": len(low),
        "expired_batches": batches.filter(
            expiry_date__lt=date.today()).count(),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def expiry(request):
    today = date.today()
    buckets = {
        "expired": Batch.objects.filter(expiry_date__lt=today).count(),
        "within30": Batch.objects.filter(
            expiry_date__gte=today,
            expiry_date__lte=today + timedelta(days=30)).count(),
        "within60": Batch.objects.filter(
            expiry_date__gt=today + timedelta(days=30),
            expiry_date__lte=today + timedelta(days=60)).count(),
        "unknown_quarantined": Batch.objects.filter(
            expiry_date__isnull=True).count(),
    }
    upcoming = Batch.objects.filter(
        expiry_date__isnull=False, expiry_date__gte=today,
        expiry_date__lte=today + timedelta(days=60),
    ).select_related("medicine").order_by("expiry_date")[:100]
    return Response({
        "buckets": buckets,
        "upcoming": [
            {"id": b.id, "batch_number": b.batch_number,
             "medicine": b.medicine.name, "expiry_date": b.expiry_date,
             "quantity": b.quantity, "days_to_expiry": b.days_to_expiry}
            for b in upcoming
        ],
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def compliance(request):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT order_id, order_date, customer_name, medicine_name,
                   prescription_number, prescription_status, violation_reason
            FROM prescription_compliance_violations
            ORDER BY order_date DESC LIMIT 500
            """
        )
        cols = [d[0] for d in cursor.description]
        rows = [dict(zip(cols, r)) for r in cursor.fetchall()]

    rx_items = OrderItem.objects.filter(medicine__prescription_required=True)
    total_rx = rx_items.count()
    violating_orders = len({r["order_id"] for r in rows})
    valid = total_rx - len(rows)
    compliance_pct = round((valid / total_rx * 100) if total_rx else 100.0, 2)
    reason_counts = Counter(r["violation_reason"] for r in rows)
    return Response({
        "total_prescription_only_sold": total_rx,
        "sold_with_valid_prescription": valid,
        "sold_without_valid_prescription": len(rows),
        "violating_orders": violating_orders,
        "compliance_percentage": compliance_pct,
        "violations_by_reason": dict(reason_counts),
        "violations": rows,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def holidays(request):
    window = int(request.query_params.get("window_days", "2"))
    holiday_dates = set(Holiday.objects.values_list("date", flat=True))

    def near_holiday(d):
        return any(abs((d - h).days) <= window for h in holiday_dates)

    delivered = Order.objects.filter(
        status="Delivered").select_related("delivery")

    def delay_stats(orders):
        delays = []
        for o in orders:
            try:
                delivery_date = o.delivery.actual_delivery_date
            except Exception:
                delivery_date = o.delivered_at.date() if o.delivered_at else None
            if delivery_date:
                delays.append((delivery_date - o.placed_at.date()).days)
        if not delays:
            return {"count": 0, "avg_delay_days": None, "delayed_gt3": 0}
        avg = sum(delays) / len(delays)
        return {"count": len(delays), "avg_delay_days": round(avg, 2),
                "delayed_gt3": sum(1 for d in delays if d > 3)}

    on_holiday, near, ordinary = [], [], []
    for o in delivered:
        d = o.placed_at.date()
        if d in holiday_dates:
            on_holiday.append(o)
        elif near_holiday(d):
            near.append(o)
        else:
            ordinary.append(o)

    return Response({
        "holidays_count": len(holiday_dates),
        "window_days": window,
        "on_holiday": delay_stats(on_holiday),
        "near_holiday": delay_stats(near),
        "ordinary": delay_stats(ordinary),
        "holidays": [
            {"date": h.date, "name": h.name, "local_name": h.local_name}
            for h in Holiday.objects.order_by("date")[:200]
        ],
        "note": ("Observational comparison only - a holiday is not assumed "
                 "to have caused any delay."),
    })
