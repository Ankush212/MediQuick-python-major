from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Order
from .serializers import (OrderCreateSerializer, OrderSerializer,
                          OrderStatusSerializer)
from .services import OrderValidationError, cancel_order, create_order


class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]
    search_fields = ["order_number", "customer__name", "customer__email"]
    ordering_fields = ["placed_at", "total", "created_at"]

    def get_queryset(self):
        qs = Order.objects.select_related(
            "customer", "prescription").prefetch_related(
            "items__medicine", "items__batch").all()
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        customer = self.request.query_params.get("customer")
        if customer:
            qs = qs.filter(customer_id=customer)
        date_from = self.request.query_params.get("date_from")
        date_to = self.request.query_params.get("date_to")
        if date_from:
            qs = qs.filter(placed_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(placed_at__date__lte=date_to)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            order = create_order(
                customer_id=data["customer"],
                items=data["items"],
                prescription_id=data.get("prescription"),
                notes=data.get("notes", ""),
            )
        except OrderValidationError as exc:
            return Response({"detail": str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(order).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["patch"], url_path="status")
    def status_update(self, request, pk=None):
        order = self.get_object()
        serializer = OrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        if new_status == "Cancelled":
            try:
                order = cancel_order(order)
            except OrderValidationError as exc:
                return Response({"detail": str(exc)},
                                status=status.HTTP_400_BAD_REQUEST)
        else:
            order.status = new_status
            if new_status == "Delivered":
                order.delivered_at = timezone.now()
            order.save(update_fields=["status", "delivered_at", "updated_at"])
        return Response(self.get_serializer(order).data)
