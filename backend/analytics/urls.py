from django.urls import path

from .views import compliance, dashboard, expiry, holidays, inventory, sales

urlpatterns = [
    path("analytics/dashboard/", dashboard, name="analytics-dashboard"),
    path("analytics/sales/", sales, name="analytics-sales"),
    path("analytics/inventory/", inventory, name="analytics-inventory"),
    path("analytics/expiry/", expiry, name="analytics-expiry"),
    path("analytics/compliance/", compliance, name="analytics-compliance"),
    path("analytics/holidays/", holidays, name="analytics-holidays"),
]
