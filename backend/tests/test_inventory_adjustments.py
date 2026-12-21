"""Tests for inventory reconciliation adjustments and integrity checks."""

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
def test_inventory_adjustment_positive_negative_and_constraints() -> None:
    """Verify cycle-count adjustments enforce non-zero delta and reserved bounds."""
    qc = User.objects.create_user(
        email="qc@pharmatrack.io", password="Pw123456!", role=RoleChoices.QC_OFFICER
    )
    cat = MedicineCategory.objects.create(name="Analgesics", code="ANA")
    mfg = Manufacturer.objects.create(name="MedCore", code="MED", country="USA")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-ADJ-1",
        generic_name="Aspirin",
        brand_name="AspiCare",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="325 mg",
        unit_price=Decimal("3.00"),
    )
    wh = Warehouse.objects.create(
        code="WH-ADJ", name="Audit Depot", address="9 St", city="NYC", country="USA"
    )
    item = InventoryItem.objects.create(
        medicine=med, warehouse=wh, quantity_on_hand=50, reserved_quantity=20
    )

    client = APIClient()
    client.force_authenticate(user=qc)
    url = reverse("inventory:stock-adjust")

    # Zero delta rejected
    zero_res = client.post(
        url,
        {"medicine": str(med.id), "warehouse": str(wh.id), "quantity_delta": 0, "reason": "Test"},
        format="json",
    )
    assert zero_res.status_code == status.HTTP_400_BAD_REQUEST

    # Reducing below reserved (50 - 35 = 15 < 20) rejected
    below_res = client.post(
        url,
        {
            "medicine": str(med.id),
            "warehouse": str(wh.id),
            "quantity_delta": -35,
            "reason": "Damaged units",
        },
        format="json",
    )
    assert below_res.status_code == status.HTTP_409_CONFLICT

    # Valid reconciliation (+15 -> 65)
    ok_res = client.post(
        url,
        {
            "medicine": str(med.id),
            "warehouse": str(wh.id),
            "quantity_delta": 15,
            "reason": "Annual cycle count gain",
        },
        format="json",
    )
    assert ok_res.status_code == status.HTTP_200_OK
    assert ok_res.json()["data"]["balance_after"] == 65
    item.refresh_from_db()
    assert item.quantity_on_hand == 65
