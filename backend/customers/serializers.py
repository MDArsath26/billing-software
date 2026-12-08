from rest_framework import serializers
from .models import Customer


class CustomerSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    name = serializers.CharField(required=True, trim_whitespace=True)
    phone = serializers.CharField(required=True, trim_whitespace=True)
    email = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=True)
    address = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=True)
    is_active = serializers.BooleanField(required=False, default=True)
    created_at = serializers.DateTimeField(read_only=True)

    def validate_name(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Customer name cannot be blank.")
        return cleaned

    def validate_phone(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Customer phone cannot be blank.")
        return cleaned

    def create(self, validated_data):
        return Customer(**validated_data).save()

    def update(self, instance, validated_data):
        instance.name = validated_data.get("name", instance.name)
        instance.phone = validated_data.get("phone", instance.phone)
        instance.email = validated_data.get("email", instance.email)
        instance.address = validated_data.get("address", instance.address)
        if "is_active" in validated_data:
            instance.is_active = bool(validated_data["is_active"])
        instance.save()
        return instance
