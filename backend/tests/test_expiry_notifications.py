"""Tests for configurable expiry alert thresholds and notification generation."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import MedicineBatch
from apps.inventory.models import Warehouse
from apps.notifications.models import Notification, NotificationCategory, NotificationSeverity
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_configurable_expiry_alert_rules_trigger_notifications() -> None:
    """Verify category-specific expiry configs control warning/critical alerts."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    cat_vac = MedicineCategory.objects.create(name="Vaccines", code="VAC")
    mfg = Manufacturer.objects.create(name="BioNova", code="BNV", country="Germany")
    dosage = DosageForm.objects.create(name="Vial", code="VIL", route_of_administration="IM")
    med = Medicine.objects.create(
        sku="SKU-VAC-EXP",
        generic_name="Vaccine Beta",
        brand_name="BetaVax",
        category=cat_vac,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="0.5 mL",
        unit_price=Decimal("30.00"),
    )
    wh = Warehouse.objects.create(
        code="WH-EXP-CFG", name="Cold Hub", address="1 St", city="NYC", country="USA"
    )
    today = date.today()
    MedicineBatch.objects.create(
        batch_number="LOT-CFG-10D",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=50),
        expiry_date=today + timedelta(days=10),
        initial_quantity=50,
        quantity_remaining=50,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    cfg_res = client.post(
        reverse("batches:expiry-alert-config-list"),
        {
            "name": "Vaccines Strict Window",
            "category": str(cat_vac.id),
            "warning_days": 90,
            "critical_days": 20,
            "notify_role": RoleChoices.QC_OFFICER,
        },
        format="json",
    )
    assert cfg_res.status_code == status.HTTP_201_CREATED

    scan_res = client.post(reverse("batches:batch-scan-expiry"))
    assert scan_res.status_code == status.HTTP_200_OK
    assert scan_res.json()["data"]["alerts_emitted"] == 1

    notif = Notification.objects.get(category=NotificationCategory.EXPIRY)
    assert notif.severity == NotificationSeverity.CRITICAL
    assert notif.target_role == RoleChoices.QC_OFFICER
