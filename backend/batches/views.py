from datetime import date, timedelta

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Batch, Supplier
from .serializers import BatchSerializer, SupplierSerializer


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["name", "city"]


class BatchViewSet(viewsets.ModelViewSet):
    serializer_class = BatchSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["batch_number", "medicine__name", "supplier__name"]
    ordering_fields = ["expiry_date", "quantity", "created_at"]

    def get_queryset(self):
        qs = Batch.objects.select_related("medicine", "supplier").all()
        medicine = self.request.query_params.get("medicine")
        if medicine:
            qs = qs.filter(medicine_id=medicine)
        alert = self.request.query_params.get("alert")
        today = date.today()
        if alert == "expired":
            qs = qs.filter(expiry_date__lt=today)
        elif alert == "expiring30":
            qs = qs.filter(expiry_date__gte=today,
                           expiry_date__lte=today + timedelta(days=30))
        elif alert == "expiring60":
            qs = qs.filter(expiry_date__gt=today + timedelta(days=30),
                           expiry_date__lte=today + timedelta(days=60))
        elif alert == "low_stock":
            qs = qs.filter(quantity__lte=10, quantity__gt=0)
        return qs
