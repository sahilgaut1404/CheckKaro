from django_filters import rest_framework as filters

from .models import Event


class EventFilter(filters.FilterSet):

    name = filters.CharFilter(
        field_name="name",
        lookup_expr="icontains",
    )

    venue = filters.CharFilter(
        field_name="venue",
        lookup_expr="icontains",
    )

    category = filters.CharFilter(
        field_name="category",
        lookup_expr="iexact",
    )

    start_date = filters.DateFilter(
        field_name="date_time",
        lookup_expr="date__gte",
    )

    end_date = filters.DateFilter(
        field_name="date_time",
        lookup_expr="date__lte",
    )

    min_price = filters.NumberFilter(
        field_name="ticket_price",
        lookup_expr="gte",
    )

    max_price = filters.NumberFilter(
        field_name="ticket_price",
        lookup_expr="lte",
    )

    class Meta:
        model = Event

        fields = [
            "name",
            "venue",
            "category",
            "start_date",
            "end_date",
            "min_price",
            "max_price",
        ]