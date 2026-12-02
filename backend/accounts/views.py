from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from .models import StoreProfile, UserProfile
from .permissions import IsStoreMember
from .serializers import (
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    UserProfileSerializer,
)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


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
                return Response({"old_password": ["Wrong password."]}, status=status.HTTP_400_BAD_REQUEST)

            user.set_password(serializer.data.get("new_password"))
            user.save()
            return Response({"detail": "Password updated successfully"}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
