from django.urls import path

from .views import health_view, login_view, logout_view, profile_view

urlpatterns = [
    path("auth/login/", login_view, name="auth-login"),
    path("auth/logout/", logout_view, name="auth-logout"),
    path("auth/profile/", profile_view, name="auth-profile"),
    path("health/", health_view, name="health"),
]
