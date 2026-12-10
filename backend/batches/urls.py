from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BatchViewSet, SupplierViewSet

router = DefaultRouter()
router.register("batches", BatchViewSet, basename="batch")
router.register("suppliers", SupplierViewSet, basename="supplier")

urlpatterns = [path("", include(router.urls))]
