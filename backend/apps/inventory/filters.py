"""Django-filter FilterSet for stock transaction history."""

import django_filters

from .models import StockTransaction


class StockTransactionFilter(django_filters.FilterSet):
    """Filter stock ledger entries by type, warehouse, medicine, and date window."""

    created_after = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")

    class Meta:
        model = StockTransaction
        fields = ["transaction_type", "warehouse", "medicine"]
