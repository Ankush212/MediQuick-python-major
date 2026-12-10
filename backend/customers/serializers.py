from rest_framework import serializers

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    orders_count = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id", "name", "email", "phone", "address", "city",
            "postal_code", "orders_count", "created_at", "updated_at",
        ]

    def get_orders_count(self, obj):
        return obj.orders.count()
