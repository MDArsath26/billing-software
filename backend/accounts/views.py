import logging

from mongoengine.connection import ConnectionFailure
from mongoengine.errors import OperationError
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import StoreProfile, UserProfile
from .permissions import IsStoreMember
from .serializers import (
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    UserProfileSerializer,
)
from .services.challenges import (
    ChallengeValidationError,
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    complete_password_reset,
    initiate_password_reset,
)
from .services.identity import get_or_create_user_identity, resolve_store_memberships

logger = logging.getLogger(__name__)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class MeAPIView(APIView):
    """Returns the authenticated user's identity, verification flags, and tenant memberships."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        identity = getattr(user, "identity", None) or get_or_create_user_identity(user)
        token = getattr(request, "auth", None)
        requested_store_id = request.META.get("HTTP_X_TENANT_ID") or (
            token.get("active_store_id") if token else None
        )
        try:
            membership_info = resolve_store_memberships(
                user, requested_store_id=requested_store_id
            )
        except (PyMongoError, OperationError, ConnectionFailure):
            logger.exception("MongoDB unavailable while resolving user store memberships.")
            return Response(
                {
                    "detail": "Store workspace status is temporarily unavailable.",
                    "database_available": False,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "id": user.id,
                "username": user.username,
                "email": identity.email if identity.email is not None else (user.email or None),
                "email_verified": bool(identity.email_verified),
                "phone": identity.phone,
                "phone_verified": bool(identity.phone_verified),
                "has_store": membership_info["has_store"],
                "stores": membership_info["stores"],
                "active_store_id": membership_info["active_store_id"],
                "role": membership_info["role"],
                "requires_shop_setup": membership_info["requires_shop_setup"],
            },
            status=status.HTTP_200_OK,
        )


class ForgotPasswordAPIView(APIView):
    """Starts single-use email/phone password recovery without revealing account existence."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            result = initiate_password_reset(
                channel=data.get("channel"),
                email=data.get("email"),
                phone=data.get("phone"),
                target=data.get("target"),
                identifier=data.get("identifier"),
                request=request,
            )
            return Response(result, status=status.HTTP_200_OK)
        except RateLimitExceededError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except RateLimitBackendUnavailableError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


class ResetPasswordAPIView(APIView):
    """Validates a single-use hashed recovery token/OTP and updates the user password."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        raw_token = data.get("token") or data.get("code") or data.get("otp")
        try:
            result = complete_password_reset(
                channel=data.get("channel"),
                email=data.get("email"),
                phone=data.get("phone"),
                target=data.get("target"),
                identifier=data.get("identifier"),
                raw_token=raw_token,
                new_password=data.get("new_password"),
                request=request,
            )
            return Response(result, status=status.HTTP_200_OK)
        except RateLimitExceededError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except RateLimitBackendUnavailableError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except ChallengeValidationError as exc:
            return Response(exc.payload, status=exc.status_code)


class SettingsAPIView(APIView):
    permission_classes = [IsAuthenticated, IsStoreMember]

    def _get_or_init_store_profile(self, request):
        store = request.tenant
        store_id = str(store.id)
        profile = StoreProfile.objects(store_id=store_id).first()
        if not profile:
            legacy = UserProfile.objects(user_id=str(request.user.id)).first()
            profile = StoreProfile(
                store_id=store_id,
                legal_name=legacy.store_name if legacy else store.name,
                trade_name=legacy.store_name if legacy else store.name,
                address_line1=legacy.address if legacy else "",
                phone=legacy.phone if legacy else "",
                gstin=legacy.gstin if legacy else "",
                email=legacy.email if legacy else "",
            )
            profile.save()
        return profile

    def _to_settings_dict(self, profile: StoreProfile) -> dict:
        address = ", ".join(
            part for part in [profile.address_line1, profile.address_line2] if part
        )
        return {
            "store_id": profile.store_id,
            "store_name": profile.trade_name or profile.legal_name or "My Billing Store",
            "address": address,
            "phone": profile.phone or "",
            "gstin": profile.gstin or "",
            "email": profile.email or "",
        }

    def get(self, request):
        profile = self._get_or_init_store_profile(request)
        return Response(self._to_settings_dict(profile))

    def put(self, request):
        profile = self._get_or_init_store_profile(request)
        serializer = UserProfileSerializer(data=request.data)
        if serializer.is_valid():
            v = serializer.validated_data
            if "store_name" in v:
                profile.trade_name = v["store_name"]
                if not profile.legal_name:
                    profile.legal_name = v["store_name"]
            if "address" in v:
                profile.address_line1 = v["address"]
                profile.address_line2 = ""
            if "phone" in v:
                profile.phone = v["phone"]
            if "gstin" in v:
                profile.gstin = v["gstin"]
            if "email" in v:
                profile.email = v["email"]
            profile.save()
            return Response(self._to_settings_dict(profile))
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            if not user.check_password(serializer.data.get("old_password")):
                return Response(
                    {"old_password": ["Wrong password."]}, status=status.HTTP_400_BAD_REQUEST
                )

            user.set_password(serializer.data.get("new_password"))
            user.save()
            return Response(
                {"detail": "Password updated successfully"}, status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
