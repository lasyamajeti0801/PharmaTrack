"""Django-filter FilterSet for medicine batch manufacturing and expiry windows."""

import django_filters

from .models import MedicineBatch


class MedicineBatchFilter(django_filters.FilterSet):
    """Filter medicine batches by status, dates, warehouse, and medicine."""

    manufactured_after = django_filters.DateFilter(
        field_name="manufacturing_date", lookup_expr="gte"
    )
    manufactured_before = django_filters.DateFilter(
        field_name="manufacturing_date", lookup_expr="lte"
    )
    expiring_after = django_filters.DateFilter(field_name="expiry_date", lookup_expr="gte")
    expiring_before = django_filters.DateFilter(field_name="expiry_date", lookup_expr="lte")

    class Meta:
        model = MedicineBatch
        fields = ["medicine", "warehouse", "status"]
