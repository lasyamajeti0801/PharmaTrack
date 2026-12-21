"""Database query-bound and API performance verification tests (Task 097)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.billing.models import DiscountRule, Invoice, InvoiceItem, TaxRule
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_invoice_and_notification_list_queries_stay_constant_without_n_plus_one():
    """Verify InvoiceViewSet and NotificationViewSet execute O(1) SQL queries as rows scale."""
    admin = User.objects.create_user(
        email="perf097@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Perf",
        last_name="Tester",
        role=RoleChoices.SUPER_ADMIN,
        is_active=True,
    )
    cat = MedicineCategory.objects.create(code="PERF-CAT", name="Perf")
    mfg = Manufacturer.objects.create(code="PERF-MFG", name="PerfLabs")
    dosage = DosageForm.objects.create(code="PERF-TAB", name="Tablet")
    med = Medicine.objects.create(
        sku="PERF-MED-01",
        brand_name="PerfRx",
        generic_name="GenericPerf",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="100mg",
        unit_price=Decimal("20.00"),
    )
    cust = PharmacyCustomer.objects.create(
        code="CUST-097",
        name="Scale Pharmacy",
        pharmacy_license="LIC-097",
        email="perf@scale097.test",
        is_verified=True,
    )
    tax = TaxRule.objects.create(code="TAX-097", name="Standard Tax", rate_percentage=Decimal("5"))
    disc = DiscountRule.objects.create(code="DISC-097", name="Volume Discount", value=Decimal("2"))

    def create_batch_records(start: int, count: int) -> None:
        for idx in range(start, start + count):
            inv = Invoice.objects.create(
                invoice_number=f"INV-097-{idx}",
                customer=cust,
                tax_rule=tax,
                discount_rule=disc,
                issue_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                total_amount=Decimal("20.00"),
            )
            InvoiceItem.objects.create(
                invoice=inv,
                medicine=med,
                description="PerfRx 100mg",
                quantity=1,
                unit_price=Decimal("20.00"),
            )
            emit_notification(
                title=f"Alert {idx}",
                message="Telemetry ping",
                category=NotificationCategory.SYSTEM,
                severity=NotificationSeverity.INFO,
                target_role=RoleChoices.SUPER_ADMIN,
                reference_key=f"perf-097-{idx}",
            )

    client = APIClient()
    client.force_authenticate(user=admin)

    create_batch_records(0, 1)
    with CaptureQueriesContext(connection) as ctx_small:
        res_small = client.get("/api/v1/invoices/")
    assert res_small.status_code == status.HTTP_200_OK

    create_batch_records(1, 10)
    with CaptureQueriesContext(connection) as ctx_large:
        res_large = client.get("/api/v1/invoices/")
    assert res_large.status_code == status.HTTP_200_OK
    assert res_large.data["count"] == 11
    # Prefetch + select_related keeps query count identical for 1 vs 11 invoices
    assert len(ctx_large) == len(ctx_small)

    with CaptureQueriesContext(connection) as notif_ctx:
        notif_res = client.get("/api/v1/notifications/")
    assert notif_res.status_code == status.HTTP_200_OK
    assert len(notif_ctx) <= 4
