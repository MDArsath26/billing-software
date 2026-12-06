from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.services.onboarding import (
    OnboardingError,
    generate_available_slug,
    provision_self_service_shop,
)
from config.idempotency import extract_idempotency_key
from tenants.models import SLUG_REGEX, Store


class ShopSlugCheckAPIView(APIView):
    """Checks whether a proposed store slug is valid and available for self-service setup."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        raw_slug = (request.query_params.get("slug") or "").strip().lower()
        name_hint = (request.query_params.get("name") or "").strip()

        if not raw_slug and name_hint:
            suggested = generate_available_slug(name_hint)
            return Response(
                {"available": True, "valid": True, "slug": suggested},
                status=status.HTTP_200_OK,
            )

        if not raw_slug or not SLUG_REGEX.match(raw_slug):
            return Response(
                {
                    "available": False,
                    "valid": False,
                    "detail": "Slug must contain only lowercase letters, numbers, and hyphens.",
                },
                status=status.HTTP_200_OK,
            )

        exists = Store.objects(slug=raw_slug).first() is not None
        return Response(
            {
                "available": not exists,
                "valid": True,
                "slug": raw_slug,
                "suggested": generate_available_slug(raw_slug) if exists else raw_slug,
            },
            status=status.HTTP_200_OK,
        )


class SelfServiceShopProvisionAPIView(APIView):
    """Autopilot shop provisioning endpoint: creates Store, OWNER membership, StoreProfile, and 14-day trial."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        idempotency_key = extract_idempotency_key(request)
        try:
            payload, code = provision_self_service_shop(
                user=request.user,
                data=data,
                idempotency_key=idempotency_key,
                request=request,
            )
            return Response(payload, status=code)
        except OnboardingError as exc:
            return Response(exc.payload, status=exc.status_code)
