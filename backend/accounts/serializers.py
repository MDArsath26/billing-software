from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import StoreMembership, UserProfile
from tenants.models import Store


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Issues JWT tokens enriched with the user's active store and role claims."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["email"] = user.email
        token["is_superuser"] = bool(user.is_superuser)

        memberships = list(StoreMembership.objects(user_id=str(user.id), is_active=True))
        stores_meta = []
        active_store_id = None
        active_role = None

        for m in memberships:
            store = Store.objects(id=m.store_id, is_deleted=False).first()
            if not store:
                continue
            stores_meta.append(
                {
                    "store_id": str(store.id),
                    "store_name": store.name,
                    "slug": store.slug,
                    "role": m.role,
                    "status": store.status,
                }
            )
            if active_store_id is None:
                active_store_id = str(store.id)
                active_role = m.role

        token["active_store_id"] = active_store_id
        token["role"] = active_role
        token["stores"] = stores_meta
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        token = self.get_token(self.user)
        data["user"] = {
            "id": self.user.id,
            "username": self.user.username,
            "email": self.user.email,
            "active_store_id": token.get("active_store_id"),
            "role": token.get("role"),
            "stores": token.get("stores", []),
        }
        return data


class UserProfileSerializer(serializers.Serializer):
    store_name = serializers.CharField(max_length=255, required=False)
    address = serializers.CharField(max_length=500, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=20, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    def update(self, instance, validated_data):
        instance.store_name = validated_data.get('store_name', instance.store_name)
        instance.address = validated_data.get('address', instance.address)
        instance.phone = validated_data.get('phone', instance.phone)
        instance.gstin = validated_data.get('gstin', instance.gstin)
        instance.email = validated_data.get('email', instance.email)
        instance.save()
        return instance

class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)
