from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views_auth import LoginView, LogoutView

# OJO: sin "/" al final porque Angular llama a /api/auth/login (ver auth.service.ts)
urlpatterns = [
    path("login", LoginView.as_view()),
    path("logout", LogoutView.as_view()),
    path("refresh", TokenRefreshView.as_view()),  # renueva la sesión mientras haya actividad
]
