from rest_framework import serializers

from .models import Prescription


class PrescriptionSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = Prescription
        fields = [
            "id", "customer", "customer_name", "prescription_number",
            "doctor_name", "issue_date", "expiry_date", "status",
            "is_expired", "notes", "created_at", "updated_at",
        ]
