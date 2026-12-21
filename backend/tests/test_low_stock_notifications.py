"""Tests for automatic low-stock alert generation and low-stock endpoint."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import InventoryItem, Warehouse
from apps.notifications.models import Notification, NotificationCategory, NotificationSeverity
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_low_stock_notification_triggered_and_deduplicated() -> None:
    """Verify stock removal below threshold creates a single unread alert and lists item."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-LS-1",
        generic_name="Amoxicillin",
        brand_name="AmoxilLow",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("4.50"),
        reorder_level=30,
    )
    wh = Warehouse.objects.create(
        code="WH-LS", name="Alert Hub", address="1 St", city="NYC", country="USA"
    )
    item = InventoryItem.objects.create(
        medicine=med, warehouse=wh, quantity_on_hand=40, reorder_threshold=30
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    removal_url = reverse("inventory:stock-removal")

    # Drop below threshold (40 -> 20)
    r1 = client.post(
        removal_url,
        {"medicine": str(med.id), "warehouse": str(wh.id), "quantity": 20},
        format="json",
    )
    assert r1.status_code == status.HTTP_200_OK
    alerts = Notification.objects.filter(
        category=NotificationCategory.LOW_STOCK, reference_key=f"low_stock:{item.id}"
    )
    assert alerts.count() == 1
    assert alerts.first().severity == NotificationSeverity.WARNING

    # Second drop (20 -> 10) must not create duplicate unread alert
    r2 = client.post(
        removal_url,
        {"medicine": str(med.id), "warehouse": str(wh.id), "quantity": 10},
        format="json",
    )
    assert r2.status_code == status.HTTP_200_OK
    assert alerts.count() == 1

    low_res = client.get(reverse("inventory:inventory-item-low-stock"))
    assert low_res.status_code == status.HTTP_200_OK
    assert low_res.json()["data"]["count"] == 1
