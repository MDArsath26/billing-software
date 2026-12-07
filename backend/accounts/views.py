import logging
from urllib.parse import urlparse

from django.conf import settings
from mongoengine.connection import ConnectionFailure
from mongoengine.errors import OperationError
from pymongo.errors import PyMongoError
from rest_framework import exceptions, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from config.audit_logger import record_platform_audit
from config.idempotency import extract_idempotency_key
from tenants.models import PlatformConfig

from .models import StoreProfile, UserIdentity, UserProfile
from .permissions import ROLE_PERMISSION_MATRIX, CanManageShopSettings
from .serializers import (
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    UserProfileSerializer,
)
from .services.bot_protection import (
    BotProtectionError,
    get_public_captcha_config,
    verify_captcha_token,
)
from .services.challenges import (
    ChallengeValidationError,
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    complete_password_reset,
    enforce_rate_limit,
    get_request_ip,
    get_resend_cooldown_seconds,
    initiate_password_reset,
    verify_initial_registration_challenge,
    verify_secondary_contact_challenge,
)
from .services.google_oauth import (
    GoogleAuthServiceError,
    authenticate_with_google,
    is_google_oauth_configured,
    issue_google_nonce,
    link_google_account,
    unlink_google_account,
)
from .services.identity import (
    StoreMembershipUnavailableError,
    build_auth_session_payload,
    get_or_create_user_identity,
    resolve_store_memberships,
    serialize_identity_status,
)
from .services.notifications import (
    is_email_delivery_configured,
    is_sms_delivery_configured,
    mask_contact_target,
)
from .services.onboarding import GSTIN_REGEX
from .services.recovery import (
    RecoveryServiceError,
    complete_support_assisted_recovery,
    submit_public_recovery_request,
)
from .services.registration import (
    RegistrationError,
    _normalize_channel_and_target,
    is_public_registration_enabled,
    register_public_user,
    request_secondary_contact_verification,
    resend_initial_verification_otp,
)

logger = logging.getLogger(__name__)
LOGIN_IP_LIMIT = 30
LOGIN_TARGET_LIMIT = 15


def _validate_google_xhr_origin(request) -> bool:
    """Enforce allowed Origin/Referer for GIS XHR requests when CORS_ALLOWED_ORIGINS is configured."""
    allowed_origins = getattr(settings, "CORS_ALLOWED_ORIGINS", []) or []
    if not allowed_origins:
        return True
    origin = (request.META.get("HTTP_ORIGIN") or "").strip().rstrip("/")
    if origin:
        return origin in allowed_origins
    referer = (request.META.get("HTTP_REFERER") or "").strip()
    if referer:
        parsed = urlparse(referer)
        ref_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        return ref_origin in allowed_origins
    return True


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        data = request.data if isinstance(request.data, dict) else {}
        ip_addr = get_request_ip(request)
        raw_identifier = (
            data.get("email")
            or data.get("phone")
            or data.get("identifier")
            or data.get("username")
            or ""
        )
        norm_id = raw_identifier.strip().lower() if isinstance(raw_identifier, str) else ""

        try:
            enforce_rate_limit("login_ip", ip_addr, LOGIN_IP_LIMIT)
            if norm_id:
                enforce_rate_limit("login_target", norm_id, LOGIN_TARGET_LIMIT)
            verify_captcha_token(data.get("captcha_token"), remote_ip=ip_addr)
        except RateLimitExceededError as exc:
            return Response(
                {"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        except RateLimitBackendUnavailableError as exc:
            return Response(
                {"detail": str(exc), "code": "CACHE_UNAVAILABLE"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except BotProtectionError as exc:
            return Response(exc.payload, status=exc.status_code)

        serializer = self.get_serializer(data=data)
        try:
            serializer.is_valid(raise_exception=True)
        except exceptions.AuthenticationFailed:
            masked_id = mask_contact_target(
                "EMAIL" if "@" in norm_id else "OTHER",
                norm_id,
            )
            record_platform_audit(
                action="USER_LOGIN_FAILED",
                entity_type="User",
                entity_id="",
                after={"identifier_masked": masked_id},
                request=request,
            )
            raise
        except (StoreMembershipUnavailableError, PyMongoError, OperationError, ConnectionFailure) as exc:
            logger.error("Login blocked: store membership lookup unavailable (%s).", type(exc).__name__)
            return Response(
                {
                    "detail": "Authentication could not verify your store workspace because the database is temporarily unavailable. Please try again.",
                    "code": "DATABASE_UNAVAILABLE",
                    "database_available": False,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        payload = serializer.validated_data
        user_obj = getattr(serializer, "user", None)
        user_meta = payload.get("user") if isinstance(payload, dict) else {}
        record_platform_audit(
            action="USER_LOGIN_SUCCESS",
            entity_type="User",
            entity_id=str(user_meta.get("id", "")),
            store_id=user_meta.get("active_store_id"),
            after={
                "email_verified": bool(user_meta.get("email_verified", False)),
                "has_store": bool(user_meta.get("has_store", False)),
            },
            actor=user_obj,
            request=request,
        )
        return Response(payload, status=status.HTTP_200_OK)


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
        except (StoreMembershipUnavailableError, PyMongoError, OperationError, ConnectionFailure):
            logger.exception("MongoDB unavailable while resolving user store memberships.")
            return Response(
                {
                    "detail": "Store workspace status is temporarily unavailable.",
                    "database_available": False,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        role = membership_info["role"]
        return Response(
            {
                "id": user.id,
                "username": user.username,
                "full_name": f"{user.first_name} {user.last_name}".strip() or user.username,
                "email": identity.email if identity.email is not None else (user.email or None),
                "email_verified": bool(identity.email_verified),
                "phone": identity.phone,
                "phone_verified": bool(identity.phone_verified),
                "google_linked": bool(identity.google_sub),
                "has_usable_password": bool(user.has_usable_password()),
                "has_store": membership_info["has_store"],
                "stores": membership_info["stores"],
                "active_store_id": membership_info["active_store_id"],
                "role": role,
                "permissions": sorted(ROLE_PERMISSION_MATRIX.get((role or "").upper(), set())),
                "requires_shop_setup": membership_info["requires_shop_setup"],
            },
            status=status.HTTP_200_OK,
        )


class OnboardingConfigAPIView(APIView):
    """Publicly exposes registration policy, bot-protection config, and support contacts."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        google_client_id = (getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "") or "").strip()
        support_email = ""
        support_phone = ""
        try:
            cfg = PlatformConfig.get_solo()
            support_email = (cfg.support_email or "").strip()
            support_phone = (cfg.support_phone or "").strip()
        except Exception:
            pass
        return Response(
            {
                "registration_enabled": is_public_registration_enabled(),
                "registration_mode": "OPEN_EMAIL_PASSWORD",
                "email_verification_required": False,
                "channels": {
                    "email_otp": is_email_delivery_configured(),
                    "phone_otp": is_sms_delivery_configured(),
                    "google_oauth": is_google_oauth_configured(),
                },
                "captcha": get_public_captcha_config(),
                "support": {
                    "support_email": support_email or None,
                    "support_phone": support_phone or None,
                },
                "google_client_id": google_client_id or None,
                "otp_length": 6,
                "resend_cooldown_seconds": get_resend_cooldown_seconds(),
            },
            status=status.HTTP_200_OK,
        )


class PublicRegisterAPIView(APIView):
    """Open V1.0 self-service email + password registration without mandatory OTP."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        idempotency_key = extract_idempotency_key(request)
        try:
            payload = register_public_user(
                channel=data.get("channel") or "EMAIL",
                email=data.get("email"),
                phone=data.get("phone"),
                password=data.get("password") or "",
                confirm_password=data.get("confirm_password"),
                full_name=data.get("full_name") or "",
                captcha_token=data.get("captcha_token"),
                idempotency_key=idempotency_key,
                request=request,
            )
            return Response(payload, status=status.HTTP_201_CREATED)
        except RegistrationError as exc:
            return Response(exc.payload, status=exc.status_code, headers=exc.headers)


class InitialVerifyOTPAPIView(APIView):
    """Verify initial signup 6-digit OTP and issue JWT session tokens."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        ip_addr = get_request_ip(request)
        try:
            enforce_rate_limit("verify_ip", ip_addr, 15)
            channel, norm_target = _normalize_channel_and_target(
                data.get("channel") or "",
                data.get("email"),
                data.get("phone"),
                data.get("target"),
            )
            enforce_rate_limit("verify_target", f"{channel}:{norm_target}", 10)
            challenge, identity = verify_initial_registration_challenge(
                channel=channel,
                target=norm_target,
                otp=str(data.get("otp") or data.get("code") or ""),
            )
        except RateLimitExceededError as exc:
            return Response({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status=429)
        except RateLimitBackendUnavailableError as exc:
            return Response({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status=503)
        except RegistrationError as exc:
            return Response(exc.payload, status=exc.status_code)
        except ChallengeValidationError as exc:
            return Response(exc.payload, status=exc.status_code)

        record_platform_audit(
            action="CONTACT_VERIFIED",
            entity_type="User",
            entity_id=str(challenge.user_id),
            after={"channel": channel},
            actor=challenge.user,
            request=request,
        )
        session = build_auth_session_payload(challenge.user, identity=identity)
        return Response(session, status=status.HTTP_200_OK)


class ResendVerificationOTPAPIView(APIView):
    """Strictly anti-enumerating resend endpoint for initial pending unverified accounts."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload = resend_initial_verification_otp(
                channel=data.get("channel") or ("PHONE" if data.get("phone") and not data.get("email") else "EMAIL"),
                target=data.get("target"),
                email=data.get("email"),
                phone=data.get("phone"),
                request=request,
            )
            return Response(payload, status=status.HTTP_202_ACCEPTED)
        except RegistrationError as exc:
            return Response(exc.payload, status=exc.status_code)


class IdentityStatusAPIView(APIView):
    """Read authenticated user's verified email, phone, and Google link status."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        identity = getattr(request.user, "identity", None) or get_or_create_user_identity(request.user)
        return Response({"identity": serialize_identity_status(request.user, identity)}, status=200)


class SecondaryVerifyRequestAPIView(APIView):
    """Request OTP verification for adding a secondary email or phone to an authenticated account."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload = request_secondary_contact_verification(
                user=request.user,
                channel=data.get("channel") or "",
                target=data.get("target") or data.get("email") or data.get("phone") or "",
                request=request,
            )
            return Response(payload, status=status.HTTP_202_ACCEPTED)
        except RegistrationError as exc:
            return Response(exc.payload, status=exc.status_code, headers=exc.headers)


class SecondaryVerifyConfirmAPIView(APIView):
    """Confirm secondary contact OTP for request.user without ever issuing JWTs."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.is_staff or request.user.is_superuser:
            return Response({"detail": "Forbidden for platform administrators."}, status=403)
        data = request.data if isinstance(request.data, dict) else {}
        ip_addr = get_request_ip(request)
        try:
            enforce_rate_limit("sec_confirm_ip", ip_addr, 15)
            channel, norm_target = _normalize_channel_and_target(
                data.get("channel") or "",
                data.get("email"),
                data.get("phone"),
                data.get("target"),
            )
            _, identity = verify_secondary_contact_challenge(
                user=request.user,
                channel=channel,
                target=norm_target,
                otp=str(data.get("otp") or data.get("code") or ""),
            )
        except RateLimitExceededError as exc:
            return Response({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status=429)
        except RateLimitBackendUnavailableError as exc:
            return Response({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status=503)
        except RegistrationError as exc:
            return Response(exc.payload, status=exc.status_code)
        except ChallengeValidationError as exc:
            return Response(exc.payload, status=exc.status_code)

        return Response(
            {
                "verified": True,
                "channel": channel,
                "identity": serialize_identity_status(request.user, identity),
            },
            status=status.HTTP_200_OK,
        )


class GoogleChallengeAPIView(APIView):
    """Issue a single-use server nonce bound to Google login or explicit link flow."""

    permission_classes = [AllowAny]

    def post(self, request):
        if not _validate_google_xhr_origin(request):
            return Response({"detail": "Origin not permitted."}, status=status.HTTP_403_FORBIDDEN)
        ip_addr = get_request_ip(request)
        try:
            enforce_rate_limit("google_challenge_ip", ip_addr, 30)
        except RateLimitExceededError as exc:
            return Response({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status=429)
        except RateLimitBackendUnavailableError as exc:
            return Response({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status=503)

        data = request.data if isinstance(request.data, dict) else {}
        try:
            result = issue_google_nonce(
                flow=data.get("flow") or "login",
                client_id=data.get("client_id"),
                user=request.user if getattr(request, "user", None) and request.user.is_authenticated else None,
            )
        except GoogleAuthServiceError as exc:
            return Response(exc.payload, status=exc.status_code)

        resp = Response(result, status=status.HTTP_200_OK)
        resp["Cache-Control"] = "no-store"
        return resp


class GoogleAuthAPIView(APIView):
    """Public Google Sign-In / Sign-Up with strict nonce, replay, OIDC aud/azp, and no auto-link."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        if not _validate_google_xhr_origin(request):
            return Response({"detail": "Origin not permitted."}, status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload, code = authenticate_with_google(
                raw_id_token=data.get("id_token") or "",
                body_nonce=data.get("nonce"),
                request=request,
            )
            return Response(payload, status=code)
        except GoogleAuthServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class GoogleLinkAPIView(APIView):
    """Explicit authenticated Google account linking."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not _validate_google_xhr_origin(request):
            return Response({"detail": "Origin not permitted."}, status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            result = link_google_account(
                user=request.user,
                raw_id_token=data.get("id_token") or "",
                body_nonce=data.get("nonce"),
                request=request,
            )
            return Response(result, status=status.HTTP_200_OK)
        except GoogleAuthServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class GoogleUnlinkAPIView(APIView):
    """Explicit authenticated Google account unlinking."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            result = unlink_google_account(user=request.user, request=request)
            return Response(result, status=status.HTTP_200_OK)
        except GoogleAuthServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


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


class PublicRecoveryRequestAPIView(APIView):
    """Public rate-limited support-assisted recovery submission with strict anti-enumeration."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload = submit_public_recovery_request(
                identifier=data.get("identifier") or data.get("email"),
                claimed_full_name=data.get("claimed_full_name") or data.get("full_name") or "",
                claimed_shop_name=data.get("claimed_shop_name") or data.get("shop_name") or "",
                contact_email=data.get("contact_email"),
                contact_phone=data.get("contact_phone") or data.get("phone"),
                reason=data.get("reason") or "",
                captcha_token=data.get("captcha_token"),
                request=request,
            )
            return Response(payload, status=status.HTTP_202_ACCEPTED)
        except RecoveryServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class PublicRecoveryCompleteAPIView(APIView):
    """Consumes an approved single-use support recovery token to set a new password."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        raw_token = data.get("token") or data.get("recovery_token")
        try:
            payload = complete_support_assisted_recovery(
                identifier=data.get("identifier") or data.get("email") or data.get("username"),
                raw_token=raw_token,
                new_password=data.get("new_password"),
                confirm_password=data.get("confirm_password"),
                request=request,
            )
            return Response(payload, status=status.HTTP_200_OK)
        except RecoveryServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class SettingsAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageShopSettings]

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
                gst_enabled=bool(legacy.gstin) if legacy else False,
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
            "legal_name": profile.legal_name or profile.trade_name or "",
            "trade_name": profile.trade_name or profile.legal_name or "",
            "address": address,
            "address_line1": profile.address_line1 or "",
            "address_line2": profile.address_line2 or "",
            "city": profile.city or "",
            "state": profile.state or "",
            "state_code": profile.state_code or "",
            "pincode": profile.pincode or "",
            "phone": profile.phone or "",
            "gst_enabled": bool(profile.gst_enabled),
            "gstin": profile.gstin or "",
            "tax_inclusive": bool(profile.tax_inclusive),
            "gst_type": profile.gst_type or "INTRA_STATE",
            "invoice_prefix": profile.invoice_prefix or "INV",
            "receipt_format": profile.receipt_format or "A4",
            "low_stock_threshold": int(profile.low_stock_threshold if profile.low_stock_threshold is not None else 5),
            "invoice_footer_notes": profile.invoice_footer_notes or "",
            "invoice_terms": profile.invoice_terms or "",
            "email": profile.email or "",
        }

    def get(self, request):
        profile = self._get_or_init_store_profile(request)
        return Response(self._to_settings_dict(profile))

    def put(self, request):
        profile = self._get_or_init_store_profile(request)
        before = self._to_settings_dict(profile)
        serializer = UserProfileSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        v = serializer.validated_data
        next_gst_enabled = v.get("gst_enabled", bool(profile.gst_enabled))
        next_gstin = (v.get("gstin", profile.gstin or "") or "").strip().upper()

        if "gstin" in v and next_gstin and "gst_enabled" not in v:
            next_gst_enabled = True

        if next_gst_enabled:
            if not next_gstin:
                return Response(
                    {"gstin": ["GSTIN is required when GST invoicing is enabled."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not GSTIN_REGEX.match(next_gstin):
                return Response(
                    {"gstin": ["Enter a valid 15-character GSTIN (e.g. 29ABCDE1234F1Z5)."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if "store_name" in v:
            profile.trade_name = v["store_name"]
            if not profile.legal_name:
                profile.legal_name = v["store_name"]
            if request.tenant.name != v["store_name"] and v["store_name"].strip():
                request.tenant.name = v["store_name"].strip()
                request.tenant.save()
        if "legal_name" in v:
            profile.legal_name = v["legal_name"]
        if "trade_name" in v:
            profile.trade_name = v["trade_name"]
        if "address_line1" in v:
            profile.address_line1 = v["address_line1"]
            if "address_line2" in v:
                profile.address_line2 = v["address_line2"]
        elif "address" in v:
            profile.address_line1 = v["address"]
            profile.address_line2 = ""
        if "city" in v:
            profile.city = v["city"]
        if "state" in v:
            profile.state = v["state"]
        if "state_code" in v:
            profile.state_code = v["state_code"]
        elif next_gst_enabled and len(next_gstin) >= 2 and not profile.state_code:
            profile.state_code = next_gstin[:2]
        if "pincode" in v:
            profile.pincode = v["pincode"]
        if "phone" in v:
            profile.phone = v["phone"]
        if "email" in v:
            profile.email = v["email"]
        profile.gst_enabled = bool(next_gst_enabled)
        profile.gstin = next_gstin if next_gst_enabled else (v.get("gstin", "") if not next_gst_enabled else next_gstin)
        if "tax_inclusive" in v:
            profile.tax_inclusive = bool(v["tax_inclusive"])
        if "gst_type" in v:
            profile.gst_type = v["gst_type"]
        if "invoice_prefix" in v and v["invoice_prefix"].strip():
            profile.invoice_prefix = v["invoice_prefix"].strip().upper()
        if "receipt_format" in v:
            profile.receipt_format = v["receipt_format"]
        if "low_stock_threshold" in v:
            profile.low_stock_threshold = int(v["low_stock_threshold"])
        if "invoice_footer_notes" in v:
            profile.invoice_footer_notes = v["invoice_footer_notes"]
        if "invoice_terms" in v:
            profile.invoice_terms = v["invoice_terms"]

        profile.save()
        after = self._to_settings_dict(profile)
        record_platform_audit(
            action="SHOP_SETTINGS_UPDATED",
            entity_type="StoreProfile",
            entity_id=str(profile.id),
            store_id=str(request.tenant.id),
            before=before,
            after=after,
            request=request,
        )
        return Response(after)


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
            record_platform_audit(
                action="PASSWORD_CHANGED",
                entity_type="User",
                entity_id=str(user.id),
                actor=user,
                request=request,
            )
            return Response(
                {"detail": "Password updated successfully"}, status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
