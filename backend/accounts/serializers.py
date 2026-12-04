from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.settings import api_settings

from accounts.services.identity import (
    get_or_create_user_identity,
    resolve_login_user,
    resolve_store_memberships,
)


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Issues JWT tokens for Shop Owners/Staff via username, verified email, or verified phone."""

    email = serializers.CharField(required=False, allow_blank=False, write_only=True)
    phone = serializers.CharField(required=False, allow_blank=False, write_only=True)
    identifier = serializers.CharField(required=False, allow_blank=False, write_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[self.username_field].required = False

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["email"] = user.email
        token["is_superuser"] = bool(user.is_superuser)

        membership_info = resolve_store_memberships(user)
        token["active_store_id"] = membership_info["active_store_id"]
        token["role"] = membership_info["role"]
        token["stores"] = membership_info["stores"]
        return token

    def validate(self, attrs):
        password = attrs.get("password") or ""
        if attrs.get("email"):
            lookup_hint = "email"
            raw_identifier = attrs["email"]
        elif attrs.get("phone"):
            lookup_hint = "phone"
            raw_identifier = attrs["phone"]
        elif attrs.get("identifier"):
            lookup_hint = "auto"
            raw_identifier = attrs["identifier"]
        elif attrs.get(self.username_field):
            lookup_hint = "auto"
            raw_identifier = attrs[self.username_field]
        else:
            raise serializers.ValidationError(
                {"username": ["Username, email, phone, or identifier is required."]}
            )

        self.user = resolve_login_user(
            raw_identifier,
            password,
            lookup_hint=lookup_hint,
            request=self.context.get("request"),
        )

        if not api_settings.USER_AUTHENTICATION_RULE(self.user):
            raise serializers.ValidationError("No active account found with the given credentials")

        refresh = self.get_token(self.user)
        identity = getattr(self.user, "identity", None) or get_or_create_user_identity(self.user)
        stores = refresh.get("stores", [])
        active_store_id = refresh.get("active_store_id")

        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": {
                "id": self.user.id,
                "username": self.user.username,
                "email": identity.email if identity.email is not None else self.user.email,
                "email_verified": bool(identity.email_verified),
                "phone": identity.phone,
                "phone_verified": bool(identity.phone_verified),
                "active_store_id": active_store_id,
                "role": refresh.get("role"),
                "stores": stores,
                "has_store": len(stores) > 0,
                "requires_shop_setup": len(stores) == 0,
            },
        }


class UserProfileSerializer(serializers.Serializer):
    store_name = serializers.CharField(max_length=255, required=False)
    address = serializers.CharField(max_length=500, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=20, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    def update(self, instance, validated_data):
        instance.store_name = validated_data.get("store_name", instance.store_name)
        instance.address = validated_data.get("address", instance.address)
        instance.phone = validated_data.get("phone", instance.phone)
        instance.gstin = validated_data.get("gstin", instance.gstin)
        instance.email = validated_data.get("email", instance.email)
        instance.save()
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)
