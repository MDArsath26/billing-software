from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    ChangePasswordAPIView,
    CustomTokenObtainPairView,
    ForgotPasswordAPIView,
    GoogleAuthAPIView,
    GoogleChallengeAPIView,
    GoogleLinkAPIView,
    GoogleUnlinkAPIView,
    IdentityStatusAPIView,
    InitialVerifyOTPAPIView,
    MeAPIView,
    OnboardingConfigAPIView,
    PublicRegisterAPIView,
    ResendVerificationOTPAPIView,
    ResetPasswordAPIView,
    SecondaryVerifyConfirmAPIView,
    SecondaryVerifyRequestAPIView,
    SettingsAPIView,
)
from .views_support import StoreEntitlementsAPIView

urlpatterns = [
    path("login/", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeAPIView.as_view(), name="auth_me"),
    path("entitlements/", StoreEntitlementsAPIView.as_view(), name="store_entitlements"),
    path("onboarding/config/", OnboardingConfigAPIView.as_view(), name="onboarding_config"),
    path("register/", PublicRegisterAPIView.as_view(), name="public_register"),
    path("verify/", InitialVerifyOTPAPIView.as_view(), name="initial_verify_otp"),
    path("verify/resend/", ResendVerificationOTPAPIView.as_view(), name="resend_verify_otp"),
    path("identity/", IdentityStatusAPIView.as_view(), name="identity_status"),
    path("identity/verify/request/", SecondaryVerifyRequestAPIView.as_view(), name="secondary_verify_request"),
    path("identity/verify/confirm/", SecondaryVerifyConfirmAPIView.as_view(), name="secondary_verify_confirm"),
    path("google/challenge/", GoogleChallengeAPIView.as_view(), name="google_challenge"),
    path("google/", GoogleAuthAPIView.as_view(), name="google_auth"),
    path("google/link/", GoogleLinkAPIView.as_view(), name="google_link"),
    path("google/unlink/", GoogleUnlinkAPIView.as_view(), name="google_unlink"),
    path("forgot-password/", ForgotPasswordAPIView.as_view(), name="forgot_password"),
    path("reset-password/", ResetPasswordAPIView.as_view(), name="reset_password"),
    path("settings/", SettingsAPIView.as_view(), name="settings"),
    path("change-password/", ChangePasswordAPIView.as_view(), name="change_password"),
]
