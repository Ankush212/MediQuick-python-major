from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, MedicineViewSet

router = DefaultRouter()
router.register("medicines", MedicineViewSet, basename="medicine")
router.register("categories", CategoryViewSet, basename="category")

urlpatterns = [path("", include(router.urls))]
