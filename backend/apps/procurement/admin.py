"""Admin registrations for procurement models."""

from django.contrib import admin

from .models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
    PurchaseRequisitionItem,
    Supplier,
    SupplierMedicine,
)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "license_number",
        "country",
        "reliability_score",
        "is_approved",
        "is_active",
    )
    list_filter = ("is_approved", "is_active", "country")
    search_fields = ("code", "name", "license_number", "email")


@admin.register(SupplierMedicine)
class SupplierMedicineAdmin(admin.ModelAdmin):
    list_display = ("supplier", "medicine", "unit_cost", "minimum_order_quantity", "is_preferred")
    list_filter = ("is_preferred",)
    search_fields = ("supplier__code", "medicine__sku")


class PurchaseRequisitionItemInline(admin.TabularInline):
    model = PurchaseRequisitionItem
    extra = 0


@admin.register(PurchaseRequisition)
class PurchaseRequisitionAdmin(admin.ModelAdmin):
    list_display = ("requisition_number", "warehouse", "status", "needed_by", "created_at")
    list_filter = ("status", "warehouse")
    search_fields = ("requisition_number",)
    inlines = [PurchaseRequisitionItemInline]


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 0


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("po_number", "supplier", "warehouse", "status", "total_amount", "created_at")
    list_filter = ("status", "warehouse", "supplier")
    search_fields = ("po_number", "supplier__code")
    inlines = [PurchaseOrderItemInline]


class GoodsReceiptItemInline(admin.TabularInline):
    model = GoodsReceiptItem
    extra = 0


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = ("receipt_number", "purchase_order", "warehouse", "status", "received_date")
    list_filter = ("status", "warehouse")
    search_fields = ("receipt_number", "purchase_order__po_number")
    inlines = [GoodsReceiptItemInline]
