"""Tests for atomic stock removal operations and negative/reserved stock protection."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import InventoryItem, Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_stock_removal_prevents_negative_and_protects_reserved() -> None:
    """Verify stock removal succeeds within available stock and blocks over-deduction."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Analgesics", code="ANA")
    mfg = Manufacturer.objects.create(name="MedCore", code="MED", country="USA")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-IBU-400",
        generic_name="Ibuprofen",
        brand_name="IbuRelief",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="400 mg",
        unit_price=Decimal("4.00"),
    )
    wh = Warehouse.objects.create(
        code="WH-WEST", name="West Hub", address="5 Bay", city="LA", country="USA"
    )
    InventoryItem.objects.create(
        medicine=med, warehouse=wh, quantity_on_hand=100, reserved_quantity=30
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    url = reverse("inventory:stock-removal")

    # Trying to remove 80 when only 70 is available (30 reserved) must fail
    over_res = client.post(
        url,
        {"medicine": str(med.id), "warehouse": str(wh.id), "quantity": 80},
        format="json",
    )
    assert over_res.status_code == status.HTTP_409_CONFLICT

    ok_res = client.post(
        url,
        {"medicine": str(med.id), "warehouse": str(wh.id), "quantity": 50},
        format="json",
    )
    assert ok_res.status_code == status.HTTP_200_OK
    assert ok_res.json()["data"]["quantity_delta"] == -50
    assert ok_res.json()["data"]["balance_after"] == 50
