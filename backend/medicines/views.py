from django.db.models import F, Sum
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Category, Medicine
from .serializers import CategorySerializer, MedicineSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["name"]


class MedicineViewSet(viewsets.ModelViewSet):
    serializer_class = MedicineSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["name", "generic_name", "brand", "manufacturer", "sku"]
    ordering_fields = ["name", "unit_price", "created_at"]

    def get_queryset(self):
        qs = (
            Medicine.objects.select_related("category")
            .annotate(stock_total=Sum("batches__quantity"))
            .order_by("name")
        )
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category_id=category)
        rx = self.request.query_params.get("prescription_required")
        if rx in ("true", "false"):
            qs = qs.filter(prescription_required=(rx == "true"))
        status = self.request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        stock_status = self.request.query_params.get("stock_status")
        if stock_status == "low":
            qs = qs.filter(stock_total__lte=F("min_stock_level"))
        elif stock_status == "out":
            qs = qs.filter(stock_total__lte=0)
        elif stock_status == "in_stock":
            qs = qs.filter(stock_total__gt=0)
        return qs
