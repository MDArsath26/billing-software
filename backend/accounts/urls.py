from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    ChangePasswordAPIView,
    CustomTokenObtainPairView,
    ForgotPasswordAPIView,
    MeAPIView,
    ResetPasswordAPIView,
    SettingsAPIView,
)

urlpatterns = [
    path("login/", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeAPIView.as_view(), name="auth_me"),
    path("forgot-password/", ForgotPasswordAPIView.as_view(), name="forgot_password"),
    path("reset-password/", ResetPasswordAPIView.as_view(), name="reset_password"),
    path("settings/", SettingsAPIView.as_view(), name="settings"),
    path("change-password/", ChangePasswordAPIView.as_view(), name="change_password"),
]
