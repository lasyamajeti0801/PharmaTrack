"""Django-filter FilterSet definitions for pharmaceutical medicine search."""

import django_filters

from .models import Medicine


class MedicineFilter(django_filters.FilterSet):
    """Multi-dimensional filterset for medicines catalog queries."""

    min_price = django_filters.NumberFilter(field_name="unit_price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="unit_price", lookup_expr="lte")
    category_code = django_filters.CharFilter(
        field_name="category__code", lookup_expr="iexact"
    )
    manufacturer_code = django_filters.CharFilter(
        field_name="manufacturer__code", lookup_expr="iexact"
    )

    class Meta:
        model = Medicine
        fields = [
            "category",
            "manufacturer",
            "dosage_form",
            "storage_condition",
            "cold_chain_required",
            "requires_controlled_handling",
            "is_active",
        ]
