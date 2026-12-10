from rest_framework import serializers

from .models import Batch, Supplier


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = "__all__"


class BatchSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True,
                                          default=None)
    is_expired = serializers.BooleanField(read_only=True)
    days_to_expiry = serializers.IntegerField(read_only=True)
    expiry_status = serializers.CharField(read_only=True)

    class Meta:
        model = Batch
        fields = [
            "id", "medicine", "medicine_name", "supplier", "supplier_name",
            "batch_number", "manufacturing_date", "expiry_date", "quantity",
            "purchase_price", "selling_price", "is_expired",
            "days_to_expiry", "expiry_status", "created_at", "updated_at",
        ]
