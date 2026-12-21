"""Tests for immutable inventory transaction history ledger and CSV export."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import TransactionType, Warehouse
from apps.inventory.services import record_stock_entry, record_stock_removal
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_transaction_history_filtering_and_csv_export() -> None:
    """Verify ledger returns filtered movements and exports CSV."""
    auditor = User.objects.create_user(
        email="aud@pharmatrack.io", password="Pw123456!", role=RoleChoices.AUDITOR
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-LEDGER-1",
        generic_name="Amoxicillin",
        brand_name="AmoxilLedger",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("4.50"),
    )
    wh = Warehouse.objects.create(
        code="WH-LDG", name="Ledger Hub", address="1 St", city="NYC", country="USA"
    )

    record_stock_entry(medicine=med, warehouse=wh, quantity=100, reference_number="GRN-01")
    record_stock_removal(medicine=med, warehouse=wh, quantity=25, reference_number="SO-01")

    client = APIClient()
    client.force_authenticate(user=auditor)
    list_url = reverse("inventory:stock-transaction-list")

    all_res = client.get(list_url)
    assert all_res.status_code == status.HTTP_200_OK
    assert all_res.json()["count"] == 2

    out_res = client.get(list_url, {"transaction_type": TransactionType.STOCK_OUT})
    assert out_res.status_code == status.HTTP_200_OK
    assert out_res.json()["count"] == 1
    assert out_res.json()["results"][0]["quantity_delta"] == -25

    csv_res = client.get(reverse("inventory:stock-transaction-export-csv"))
    assert csv_res.status_code == status.HTTP_200_OK
    assert "SKU-LEDGER-1" in csv_res.content.decode("utf-8")
