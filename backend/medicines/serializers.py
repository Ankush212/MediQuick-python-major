from rest_framework import serializers

from .models import Category, Medicine


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = "__all__"


class MedicineSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    current_stock = serializers.SerializerMethodField()
    is_low_stock = serializers.SerializerMethodField()

    def get_current_stock(self, obj):
        stock = getattr(obj, "stock_total", None)
        return obj.current_stock if stock is None else (stock or 0)

    def get_is_low_stock(self, obj):
        return self.get_current_stock(obj) <= obj.min_stock_level

    class Meta:
        model = Medicine
        fields = [
            "id", "name", "generic_name", "brand", "category", "category_name",
            "description", "manufacturer", "prescription_required",
            "unit_price", "min_stock_level", "status", "sku",
            "current_stock", "is_low_stock", "created_at", "updated_at",
        ]
