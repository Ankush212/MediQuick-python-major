from rest_framework import serializers

from .models import Order, OrderDelivery, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number",
                                         read_only=True, default=None)

    class Meta:
        model = OrderItem
        fields = [
            "id", "medicine", "medicine_name", "batch", "batch_number",
            "quantity", "unit_price", "total_price",
        ]


class OrderDeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderDelivery
        fields = "__all__"


class OrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    prescription_number = serializers.CharField(
        source="prescription.prescription_number", read_only=True, default=None)
    items = OrderItemSerializer(many=True, read_only=True)
    delivery = OrderDeliverySerializer(read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "order_number", "customer", "customer_name",
            "prescription", "prescription_number", "status",
            "subtotal", "total", "notes", "placed_at", "delivered_at",
            "items", "delivery", "created_at", "updated_at",
        ]


class OrderCreateSerializer(serializers.Serializer):
    customer = serializers.IntegerField()
    prescription = serializers.IntegerField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    items = serializers.ListField(
        child=serializers.DictField(), allow_empty=False)


class OrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=["Pending", "Confirmed", "Processing", "Packed",
                 "Shipped", "Delivered", "Cancelled"])
