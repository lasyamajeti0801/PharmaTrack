"""Tests for Task 088 inventory transaction statistical anomaly detection."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.inventory.services import record_stock_entry, record_stock_removal
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_anomaly_detection_identifies_abnormal_stock_spike():
    auditor = User.objects.create_user(
        email="aud088@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Sys",
        last_name="Auditor",
        role=RoleChoices.AUDITOR,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="ANMCAT088", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG088", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB088", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-088-1",
        brand_name="CareMed 088",
        generic_name="Aspirin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="100mg",
        unit_price="5.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-088",
        name="Audit Hub 088",
        city="Boston",
        state="MA",
        country="USA",
    )

    record_stock_entry(
        medicine=medicine,
        warehouse=warehouse,
        quantity=5000,
        reference_number="INIT-088",
        performed_by=auditor,
    )
    for idx in range(8):
        record_stock_removal(
            medicine=medicine,
            warehouse=warehouse,
            quantity=10 + (idx % 3),
            reference_number=f"NORM-088-{idx}",
            performed_by=auditor,
        )
    # Abnormal spike removal (2500 units vs normal ~11)
    record_stock_removal(
        medicine=medicine,
        warehouse=warehouse,
        quantity=2500,
        reference_number="SPIKE-088",
        performed_by=auditor,
    )

    client = APIClient()
    client.force_authenticate(user=auditor)
    resp = client.get("/api/v1/analytics/anomalies/")
    assert resp.status_code == status.HTTP_200_OK
    data = resp.data["data"]
    assert data["source"] == "live_stock_transactions"
    assert data["anomaly_count"] >= 1
    refs = {a["reference"] for a in data["anomalies"]}
    assert "SPIKE-088" in refs or "INIT-088" in refs
