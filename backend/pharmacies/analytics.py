from decimal import Decimal
from datetime import datetime, time, timedelta

from django.db.models import F, Max, Sum
from django.utils import timezone

from deliveries.models import Delivery
from inventory.models import PurchaseOrder, StockBatch, StockMovement, Supplier
from orders.models import Customer, Order, OrderItem
from payments.models import Payment
from prescriptions.models import Prescription

from .models import Pharmacy, PharmacyStaff


def pharmacy_usage(pharmacy: Pharmacy) -> dict:
    """Return an operational usage snapshot for one workspace."""
    today = timezone.localdate()
    paid = Payment.objects.filter(
        pharmacy=pharmacy,
        status=Payment.Status.COMPLETED,
    )
    latest_values = [
        pharmacy.updated_at,
        Order.objects.filter(pharmacy=pharmacy).aggregate(value=Max("updated_at"))["value"],
        Payment.objects.filter(pharmacy=pharmacy).aggregate(value=Max("updated_at"))["value"],
        PurchaseOrder.objects.filter(pharmacy=pharmacy).aggregate(value=Max("updated_at"))["value"],
        Delivery.objects.filter(pharmacy=pharmacy).aggregate(value=Max("updated_at"))["value"],
        Prescription.objects.filter(pharmacy=pharmacy).aggregate(value=Max("updated_at"))["value"],
        StockMovement.objects.filter(pharmacy=pharmacy).aggregate(value=Max("created_at"))["value"],
        PharmacyStaff.objects.filter(pharmacy=pharmacy).aggregate(value=Max("updated_at"))["value"],
    ]
    last_activity = max((value for value in latest_values if value is not None), default=None)

    return {
        "pharmacy_id": pharmacy.id,
        "pharmacy_name": pharmacy.name,
        "status": pharmacy.status,
        "created_at": pharmacy.created_at,
        "staff_count": PharmacyStaff.objects.filter(pharmacy=pharmacy).count(),
        "active_staff_count": PharmacyStaff.objects.filter(
            pharmacy=pharmacy, is_active=True
        ).count(),
        "customer_count": Customer.objects.filter(pharmacy=pharmacy).count(),
        "active_customer_count": Customer.objects.filter(
            pharmacy=pharmacy, is_active=True
        ).count(),
        "medication_count": pharmacy.medications.count(),
        "stock_batch_count": StockBatch.objects.filter(pharmacy=pharmacy).count(),
        "available_stock_units": StockBatch.objects.filter(
                pharmacy=pharmacy,
                is_active=True,
                expiry_date__gte=today,
            ).aggregate(total=Sum("quantity"))["total"] or 0,
        "supplier_count": Supplier.objects.filter(pharmacy=pharmacy).count(),
        "purchase_order_count": PurchaseOrder.objects.filter(pharmacy=pharmacy).count(),
        "sales_count": Order.objects.filter(pharmacy=pharmacy).count(),
        "payment_count": Payment.objects.filter(pharmacy=pharmacy).count(),
        "completed_payment_count": paid.count(),
        "gross_revenue": paid.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
        "prescription_count": Prescription.objects.filter(pharmacy=pharmacy).count(),
        "delivery_count": Delivery.objects.filter(pharmacy=pharmacy).count(),
        "last_activity_at": last_activity,
    }


def pharmacy_activity(pharmacy: Pharmacy, limit: int = 20) -> list[dict]:
    """Return recent workspace record changes without exposing customer clinical details."""
    events = []

    def add_rows(queryset, event_type, describe):
        for row in queryset[:limit]:
            timestamp = row["timestamp"]
            if timestamp is not None:
                events.append(
                    {
                        "timestamp": timestamp,
                        "event_type": event_type,
                        "description": describe(row),
                        "actor_email": row.get("actor_email") or "",
                        "reference": row.get("reference") or "",
                    }
                )

    add_rows(
        Order.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("updated_at"))
        .order_by("-timestamp")
        .values("timestamp", "status", reference=F("order_number"), actor_email=F("served_by__email")),
        "SALE",
        lambda row: f"Sale {row['reference']} is {row['status'].lower().replace('_', ' ')}.",
    )
    add_rows(
        Payment.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("updated_at"))
        .order_by("-timestamp")
        .values("timestamp", "status", reference=F("transaction_reference"), actor_email=F("recorded_by__email")),
        "PAYMENT",
        lambda row: f"Payment {row['reference']} is {row['status'].lower()}.",
    )
    add_rows(
        PurchaseOrder.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("updated_at"))
        .order_by("-timestamp")
        .values("timestamp", "status", reference=F("po_number"), actor_email=F("received_by__email")),
        "PURCHASE_ORDER",
        lambda row: f"Purchase order {row['reference']} is {row['status'].lower()}.",
    )
    add_rows(
        Delivery.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("updated_at"))
        .order_by("-timestamp")
        .values("timestamp", "status", reference=F("tracking_code"), actor_email=F("driver__email")),
        "DELIVERY",
        lambda row: f"Delivery {row['reference']} is {row['status'].lower().replace('_', ' ')}.",
    )
    add_rows(
        Prescription.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("updated_at"))
        .order_by("-timestamp")
        .values("timestamp", "status", reference=F("id"), actor_email=F("reviewed_by__email")),
        "PRESCRIPTION",
        lambda row: f"Prescription {row['reference']} is {row['status'].lower()}.",
    )
    add_rows(
        StockMovement.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("created_at"))
        .order_by("-created_at")
        .values("timestamp", "movement_type", reference=F("batch__batch_number"), actor_email=F("performed_by__email")),
        "STOCK",
        lambda row: f"Stock movement {row['movement_type'].lower()} was recorded for batch {row['reference']}.",
    )
    add_rows(
        PharmacyStaff.objects.filter(pharmacy=pharmacy)
        .annotate(timestamp=F("updated_at"))
        .order_by("-timestamp")
        .values("timestamp", "role", "is_active", reference=F("user__email")),
        "STAFF",
        lambda row: (
            f"Staff membership for {row['reference']} is "
            f"{'active' if row['is_active'] else 'inactive'} as {row['role'].lower().replace('_', ' ')}."
        ),
    )

    events.append(
        {
            "timestamp": pharmacy.updated_at,
            "event_type": "WORKSPACE",
            "description": f"Workspace is {pharmacy.status.lower()}.",
            "actor_email": getattr(pharmacy.created_by, "email", "") or "",
            "reference": pharmacy.slug,
        }
    )

    events.sort(key=lambda event: event["timestamp"], reverse=True)
    return events[:limit]


def workspace_report(pharmacy: Pharmacy, days: int = 30) -> dict:
    """Return an owner-facing business dashboard for a rolling date range."""
    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)
    start_at = timezone.make_aware(datetime.combine(start_date, time.min))
    end_at = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    period_orders = Order.objects.filter(
        pharmacy=pharmacy,
        created_at__gte=start_at,
        created_at__lt=end_at,
    )
    period_payments = Payment.objects.filter(
        pharmacy=pharmacy,
        status=Payment.Status.COMPLETED,
        created_at__gte=start_at,
        created_at__lt=end_at,
    )

    daily_totals = {}
    for created_at, amount in period_payments.values_list("created_at", "amount").iterator(chunk_size=1000):
        day = timezone.localtime(created_at).date().isoformat()
        totals = daily_totals.setdefault(day, {"amount": Decimal("0.00"), "payment_count": 0})
        totals["amount"] += amount
        totals["payment_count"] += 1
    daily_revenue = [
        {"day": day, "amount": str(values["amount"]), "payment_count": values["payment_count"]}
        for day, values in sorted(daily_totals.items())
    ]
    best_sellers = (
        OrderItem.objects.filter(
            order__pharmacy=pharmacy,
            order__created_at__gte=start_at,
            order__created_at__lt=end_at,
        )
        .exclude(order__status=Order.Status.CANCELLED)
        .values("medication_id", "medication__name", "medication__sku")
        .annotate(quantity_sold=Sum("quantity"), sales_amount=Sum("line_total"))
        .order_by("-quantity_sold", "medication__name")[:5]
    )
    live_batches = StockBatch.objects.filter(
        pharmacy=pharmacy,
        is_active=True,
        expiry_date__gte=today,
    )

    return {
        "pharmacy_id": pharmacy.id,
        "pharmacy_name": pharmacy.name,
        "period_days": days,
        "start_date": start_date,
        "end_date": today,
        "order_count": period_orders.count(),
        "completed_order_count": period_orders.filter(
            status__in=(Order.Status.COMPLETED, Order.Status.DELIVERED)
        ).count(),
        "pending_order_count": period_orders.filter(
            status__in=(Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.PREPARING)
        ).count(),
        "paid_revenue": period_payments.aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00"),
        "paid_payment_count": period_payments.count(),
        "customer_count": Customer.objects.filter(
            pharmacy=pharmacy, is_active=True
        ).count(),
        "low_stock_batch_count": live_batches.filter(quantity__lte=F("reorder_level")).count(),
        "expiring_batch_count": live_batches.filter(
            expiry_date__lte=today + timedelta(days=30)
        ).count(),
        "daily_revenue": daily_revenue,
        "best_sellers": [
            {
                **row,
                "sales_amount": str(row["sales_amount"]),
            }
            for row in best_sellers
        ],
    }

