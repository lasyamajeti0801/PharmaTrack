"""Comprehensive cross-module backend integration tests (Task 094)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.billing.models import InvoiceStatus, TaxRule
from apps.inventory.models import InventoryItem, StockTransaction, Warehouse
from apps.notifications.models import Notification
from apps.orders.models import Distributor, PharmacyCustomer, SalesOrderStatus, ShipmentStatus
from apps.procurement.models import PurchaseOrderStatus, Supplier
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_complete_supply_chain_procure_to_cash_and_analytics_flow():
    """Verify Procurement -> Batches -> Inventory -> Orders -> Billing -> ML flow."""
    pharmacist = User.objects.create_user(
        email="pharm094@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    wh_mgr = User.objects.create_user(
        email="wh094@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Warehouse",
        last_name="Manager",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    finance = User.objects.create_user(
        email="fin094@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Finance",
        last_name="Director",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    distributor_user = User.objects.create_user(
        email="dist094@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fleet",
        last_name="Operator",
        role=RoleChoices.DISTRIBUTOR,
        is_active=True,
    )
    auditor = User.objects.create_user(
        email="aud094@pharmatrack.test",
        password="StrongPassword123!",
        first_name="System",
        last_name="Auditor",
        role=RoleChoices.AUDITOR,
        is_active=True,
    )

    category = MedicineCategory.objects.create(code="E2E-CAT", name="Biologics")
    manufacturer = Manufacturer.objects.create(code="E2E-MFG", name="Helix Bio")
    dosage = DosageForm.objects.create(code="E2E-VIAL", name="Vial", route_of_administration="iv")
    medicine = Medicine.objects.create(
        sku="E2E-INS-094",
        brand_name="GlargineE2E",
        generic_name="Insulin Glargine",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="100U/mL",
        unit_price=Decimal("80.00"),
        reorder_level=20,
        cold_chain_required=True,
    )
    warehouse = Warehouse.objects.create(
        code="WH-E2E-094",
        name="Cryo Hub E2E",
        city="Boston",
        state="MA",
        country="USA",
        supports_cold_chain=True,
    )
    supplier = Supplier.objects.create(
        code="SUP-E2E-094",
        name="Nordic Cold Supply",
        license_number="LIC-SUP-094",
        email="supply@nordic094.test",
        is_approved=True,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-E2E-094",
        name="Metro General Pharmacy",
        pharmacy_license="LIC-CUST-094",
        email="ap@metro094.test",
        is_verified=True,
        credit_limit=Decimal("50000.00"),
    )
    carrier = Distributor.objects.create(
        code="CAR-E2E-094",
        name="CryoExpress Fleet",
        license_number="DIST-LIC-094",
        email="dispatch@cryoexpress094.test",
        supports_cold_chain=True,
    )
    tax_rule = TaxRule.objects.create(
        code="VAT-094",
        name="Medical Excise 5%",
        rate_percentage=Decimal("5.00"),
        is_active=True,
    )

    today = date.today()
    client = APIClient()

    # 1. Procurement: PO over $5,000 requires Finance Manager approval
    client.force_authenticate(user=pharmacist)
    po_res = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-E2E-094",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "expected_delivery_date": (today + timedelta(days=3)).isoformat(),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 120, "unit_cost": "50.00"}
            ],
        },
        format="json",
    )
    assert po_res.status_code == status.HTTP_201_CREATED
    po_id = po_res.data["id"]
    po_item_id = po_res.data["items"][0]["id"]

    # High-value PO approval blocked for Pharmacist
    blocked_approve = client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    assert blocked_approve.status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=finance)
    ok_approve = client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    assert ok_approve.status_code == status.HTTP_200_OK
    client.post(f"/api/v1/purchase-orders/{po_id}/dispatch/")

    # 2. Warehouse Goods Receipt -> Batch + Inventory sync
    client.force_authenticate(user=wh_mgr)
    gr_res = client.post(
        "/api/v1/goods-receipts/",
        {
            "receipt_number": "GRN-E2E-094",
            "purchase_order": po_id,
            "items": [
                {
                    "po_item": po_item_id,
                    "quantity_received": 120,
                    "batch_number": "BAT-E2E-094A",
                    "manufacturing_date": (today - timedelta(days=15)).isoformat(),
                    "expiry_date": (today + timedelta(days=240)).isoformat(),
                }
            ],
        },
        format="json",
    )
    assert gr_res.status_code == status.HTTP_201_CREATED
    assert (
        client.get(f"/api/v1/purchase-orders/{po_id}/").data["status"]
        == PurchaseOrderStatus.RECEIVED
    )
    inv_item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse)
    assert inv_item.quantity_on_hand == 120

    # 3. Order Creation + FEFO Reservation + Cold-Chain Shipment + POD
    client.force_authenticate(user=pharmacist)
    so_res = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-E2E-094",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 25}],
        },
        format="json",
    )
    assert so_res.status_code == status.HTTP_201_CREATED
    so_id = so_res.data["id"]
    approve_so = client.post(f"/api/v1/sales-orders/{so_id}/approve/")
    assert approve_so.status_code == status.HTTP_200_OK

    client.force_authenticate(user=distributor_user)
    ship_res = client.post(
        "/api/v1/shipments/",
        {
            "shipment_number": "SHP-E2E-094",
            "sales_order": so_id,
            "distributor": str(carrier.id),
            "carrier_name": "CryoExpress Fleet",
        },
        format="json",
    )
    assert ship_res.status_code == status.HTTP_201_CREATED
    ship_id = ship_res.data["id"]

    pod_res = client.post(
        f"/api/v1/shipments/{ship_id}/proof-of-delivery/",
        {
            "recipient_name": "Dr. E2E Receiver",
            "recipient_title": "Pharmacy Lead",
            "package_intact": True,
            "temperature_verified": True,
        },
        format="json",
    )
    assert pod_res.status_code == status.HTTP_201_CREATED
    assert client.get(f"/api/v1/shipments/{ship_id}/").data["status"] == ShipmentStatus.DELIVERED
    assert client.get(f"/api/v1/sales-orders/{so_id}/").data["status"] == SalesOrderStatus.DELIVERED

    # 4. Billing: Invoice + Tax + PDF + Settlement
    client.force_authenticate(user=finance)
    inv_res = client.post(
        "/api/v1/invoices/from-order/",
        {"sales_order": so_id, "tax_rule": str(tax_rule.id)},
        format="json",
    )
    assert inv_res.status_code == status.HTTP_201_CREATED
    inv_id = inv_res.data["id"]
    # 25 * $80 = $2,000 + 5% tax ($100) = $2,100.00
    assert inv_res.data["total_amount"] == "2100.00"

    pdf_res = client.get(f"/api/v1/invoices/{inv_id}/download-pdf/")
    assert pdf_res.status_code == status.HTTP_200_OK
    assert pdf_res.content.startswith(b"%PDF")

    pay_res = client.post(
        "/api/v1/payments/",
        {"transaction_reference": "TXN-E2E-094", "invoice": inv_id, "amount": "2100.00"},
        format="json",
    )
    assert pay_res.status_code == status.HTTP_201_CREATED
    assert client.get(f"/api/v1/invoices/{inv_id}/").data["status"] == InvoiceStatus.PAID

    # 5. Analytics + Search + Auditor read-only verification
    client.force_authenticate(user=auditor)
    analytics_res = client.get("/api/v1/analytics/reorder-recommendations/")
    assert analytics_res.status_code == status.HTTP_200_OK
    search_res = client.get("/api/v1/search/?q=E2E-094")
    assert search_res.status_code == status.HTTP_200_OK
    assert search_res.data["data"]["total_results"] >= 3
    auditor_post = client.post("/api/v1/warehouses/", {"code": "AUD-BLOCK"})
    assert auditor_post.status_code == status.HTTP_403_FORBIDDEN
    assert StockTransaction.objects.filter(medicine=medicine).exists()


@pytest.mark.django_db
def test_cold_chain_excursion_and_qc_workflow_enforces_safety_controls():
    """Verify cold-chain excursion alerts and Auditor immutability across modules."""
    qc = User.objects.create_user(
        email="qc094@pharmatrack.test",
        password="StrongPassword123!",
        first_name="QC",
        last_name="Officer",
        role=RoleChoices.QC_OFFICER,
        is_active=True,
    )
    warehouse = Warehouse.objects.create(
        code="WH-QC-094",
        name="Cryo Vault QC",
        city="Boston",
        state="MA",
        country="USA",
        supports_cold_chain=True,
    )

    client = APIClient()
    client.force_authenticate(user=qc)
    excursion = client.post(
        "/api/v1/temperature-logs/",
        {
            "warehouse": str(warehouse.id),
            "sensor_id": "SNS-E2E-94",
            "temperature_celsius": "12.50",
            "notes": "Door seal failure",
        },
        format="json",
    )
    assert excursion.status_code == status.HTTP_201_CREATED
    assert excursion.data["is_excursion"] is True
    assert Notification.objects.filter(
        reference_key__startswith=f"temp-excursion:{excursion.data['id']}:"
    ).count() == 2
