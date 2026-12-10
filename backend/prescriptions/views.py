from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Prescription
from .serializers import PrescriptionSerializer


class PrescriptionViewSet(viewsets.ModelViewSet):
    serializer_class = PrescriptionSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["prescription_number", "doctor_name", "customer__name"]
    ordering_fields = ["issue_date", "expiry_date", "created_at"]

    def get_queryset(self):
        qs = Prescription.objects.select_related("customer").all()
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        customer = self.request.query_params.get("customer")
        if customer:
            qs = qs.filter(customer_id=customer)
        return qs

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        rx = self.get_object()
        rx.status = "Verified"
        rx.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(rx).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        rx = self.get_object()
        rx.status = "Rejected"
        rx.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(rx).data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED,
                        headers=headers)
