from django.urls import include, path

urlpatterns = [
    path("api/", include("core.urls")),
    path("api/", include("medicines.urls")),
    path("api/", include("batches.urls")),
    path("api/", include("customers.urls")),
    path("api/", include("prescriptions.urls")),
    path("api/", include("orders.urls")),
    path("api/", include("analytics.urls")),
]
