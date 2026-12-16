# apps/accounts/view.py
#
# ─────────────────────────────────────────────────────────────────────────────
# UNREVIEWED LEGACY VIEWS  (singular module = not yet reviewed)
#
# The reviewed views live in the sibling package: apps/accounts/views/
#   auth.py · email_verification.py · password_reset.py · social_auth.py
#
# Moving a workflow here -> views/<topic>.py is how it gets "reviewed".
# When this file is empty, delete it.
#
# NOTE: the plural package apps/accounts/views/ takes import precedence over
# this module. Never recreate apps/accounts/views.py next to it.
# Bodies below are verbatim from the old views.py (dead code, comments and
# print statements intentionally left untouched).
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

import logging

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from apps.core.error_codes import ErrorCode
from apps.core.api.views import BaseAPIView
from apps.core.exceptions import DomainError

from apps.accounts.services.otp_service import send_phone_otp, verify_phone_otp
from .models import UserProfile
from .services import (
    get_user_addresses,
    get_user_profile,
    update_user_profile,
    update_user_avatar,
    create_user_address,
    update_user_address,
    delete_user_address,
    set_default_address,
)
from .serializers import (
    SendPhoneOTPSerializer,
    VerifyPhoneOTPSerializer,
    UserSerializer,
    ChangePasswordSerializer,
    ProfileUpdateSerializer,
    AvatarUploadSerializer,
    UserAddressSerializer,
    DeleteAccountSerializer,
    EmailChangeRequestSerializer,
    EmailChangeConfirmSerializer,
    VerifySecurityOTPSerializer,
    SendSecurityOTPSerializer,
)


# Same logger name as the old apps/accounts/views.py so log records keep
# their existing "name" field after the split.
logger = logging.getLogger("apps.accounts.views")

'''
# ─── Change Password ───────────────────────────────────────────────────────────

class ChangePasswordView(BaseAPIView):
    """
    POST /api/accounts/change-password/

    Permissions:
        IsAuthenticated — must be logged in.

    Success (200):
        Password changed. All existing sessions invalidated.

    Errors:
        400 — Validation failure, incorrect current password.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Password change failed — validation error",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Password change failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError if current password is wrong.
        # Global exception handler converts it to correct response.
        change_user_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )

        return self.success_response(
            message=_("Password changed successfully. Please log in again."),
        )


# ─── Email Change Request ──────────────────────────────────────────────────────

class EmailChangeRequestView(BaseAPIView):
    """
    POST /api/accounts/update-email/

    Permissions:
        IsAuthenticated — must be logged in.
        # NOTE: IsVerified not enforced here.
        # Add IsVerified later if business rules require it.

    Flow:
        1. Validate new email and password format.
        2. Service verifies password, checks email availability.
        3. Service creates PendingEmailChange record.
        4. Verification email sent to new address.
        5. Security notification sent to old address.

    Success (200):
        Verification email dispatched to new address.

    Errors:
        400 — Validation failure, wrong password.
        409 — New email already taken.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = EmailChangeRequestSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Email change request failed — validation error",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Email change request failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError for wrong password or taken email.
        # Global exception handler converts it to correct response.
        request_email_change(
            user=request.user,
            new_email=serializer.validated_data["new_email"],
            password=serializer.validated_data["password"],
        )

        return self.success_response(
            message=_(
                "Verification email sent to your new address. "
                "Please verify it to complete the change."
            ),
        )


# ─── Email Change Confirm ──────────────────────────────────────────────────────

class EmailChangeConfirmView(BaseAPIView):
    """
    POST /api/accounts/update-email/confirm/

    Permissions:
        AllowAny — token itself is the authentication mechanism.

    Success (200):
        Email updated. All existing sessions invalidated.

    Errors:
        400 — Invalid token, expired, already used.
    """

    permission_classes = [AllowAny]
    serializer_class = EmailChangeConfirmSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Email change confirm failed — invalid token format",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid token."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError for all invalid token states.
        # Global exception handler converts it to correct response.
        confirm_email_change(
            token_value=serializer.validated_data["token"],
        )

        return self.success_response(
            message=_(
                "Email updated successfully. "
                "Please log in again with your new email address."
            ),
        )

'''


# ─── Profile ───────────────────────────────────────────────────────────────────

class ProfileView(BaseAPIView):
    """
    GET   /api/accounts/profile/ — Retrieve own profile.
    PATCH /api/accounts/profile/ — Partially update own profile.

    Permissions:
        IsAuthenticated — profile is private to the owner.

    GET Success (200):
        Returns full user + nested profile + addresses.

    PATCH Success (200):
        Returns full user + updated nested profile data.

    Errors:
        400 — Validation failure or profile not found.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        user = get_user_profile(user_id=request.user.id)

        logger.info("Profile retrieved", extra=log_context)

        return self.success_response(
            data=UserSerializer(user).data,
            message=_("Profile retrieved successfully."),
        )

    def patch(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = ProfileUpdateSerializer(data=request.data, partial=True)

        if not serializer.is_valid():
            logger.warning(
                "Profile update validation failed",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Profile update failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError for not found.
        # Global exception handler converts to correct response.
        user = update_user_profile(
            user_id=request.user.id,
            data=serializer.validated_data,
        )

        logger.info("Profile updated successfully", extra=log_context)

        return self.success_response(
            data=UserSerializer(user).data,
            message=_("Profile updated successfully."),
        )

    # PUT as alias for PATCH — both do partial update
    put = patch


# ─── Avatar Upload ─────────────────────────────────────────────────────────────

class AvatarUploadView(BaseAPIView):
    """
    POST /api/accounts/profile/avatar/

    Permissions:
        IsAuthenticated — only the owner can upload their avatar.

    Parsers:
        MultiPartParser + FormParser — required for file upload.

    Success (200):
        Returns absolute URL of the newly uploaded avatar.

    Errors:
        400 — File missing, invalid type, exceeds size limit.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    serializer_class = AvatarUploadSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Avatar upload validation failed",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Avatar upload failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service handles old avatar deletion + new avatar save.
        # Returns URL string of new avatar.
        avatar_url = update_user_avatar(
            user_id=request.user.id,
            new_avatar=serializer.validated_data["avatar"],
        )

        logger.info("Avatar updated successfully", extra=log_context)

        return self.success_response(
            data={"avatar": avatar_url},
            message=_("Avatar uploaded successfully."),
        )


# ─── Address List + Create ─────────────────────────────────────────────────────

class AddressListCreateView(BaseAPIView):
    """
    GET  /api/accounts/addresses/ — list all user addresses.
    POST /api/accounts/addresses/ — create new address.

    Permissions:
        IsAuthenticated — addresses are private to the owner.

    GET Success (200):
        Returns list of all addresses.

    POST Success (201):
        Returns newly created address.

    Errors:
        400 — Validation failure on create.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        addresses = get_user_addresses(user_id=request.user.id)
        return self.list_response(
            data=UserAddressSerializer(addresses, many=True).data,
            message=_("Addresses retrieved successfully."),
        )

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = UserAddressSerializer(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Address creation validation failed",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Address creation failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError on failure.
        # Global exception handler converts to correct response.
        address = create_user_address(
            user_id=request.user.id,
            data=serializer.validated_data,
        )

        logger.info(
            "Address created successfully",
            extra={**log_context, "address_id": address.id},
        )

        return self.created_response(
            data=UserAddressSerializer(address).data,
            message=_("Address added successfully."),
        )


# ─── Address Detail ────────────────────────────────────────────────────────────

class AddressDetailView(BaseAPIView):
    """
    PUT    /api/accounts/addresses/<id>/ — update address.
    DELETE /api/accounts/addresses/<id>/ — delete address.

    Permissions:
        IsAuthenticated — ownership enforced in service layer.

    Errors:
        400 — Address not found, validation failure.
    """

    permission_classes = [IsAuthenticated]

    def put(self, request: Request, pk: int) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = UserAddressSerializer(data=request.data, partial=True)

        if not serializer.is_valid():
            logger.warning(
                "Address update validation failed",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Address update failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError if not found or not owned.
        # Global exception handler converts to correct response.
        address = update_user_address(
            user_id=request.user.id,
            address_id=pk,
            data=serializer.validated_data,
        )

        logger.info(
            "Address updated successfully",
            extra={**log_context, "address_id": pk},
        )

        return self.success_response(
            data=UserAddressSerializer(address).data,
            message=_("Address updated successfully."),
        )

    def delete(self, request: Request, pk: int) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        # Service raises DomainError if not found or not owned.
        delete_user_address(
            user_id=request.user.id,
            address_id=pk,
        )

        logger.info(
            "Address deleted successfully",
            extra={**log_context, "address_id": pk},
        )

        return self.success_response(
            message=_("Address deleted successfully."),
        )


# ─── Address Set Default ───────────────────────────────────────────────────────

class AddressSetDefaultView(BaseAPIView):
    """
    PATCH /api/accounts/addresses/<id>/set-default/

    Permissions:
        IsAuthenticated — ownership enforced in service layer.

    Success (200):
        Returns updated address with is_default=True.

    Errors:
        400 — Address not found or not owned.
    """

    permission_classes = [IsAuthenticated]

    def patch(self, request: Request, pk: int) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        # Service raises DomainError if not found or not owned.
        address = set_default_address(
            user_id=request.user.id,
            address_id=pk,
        )

        logger.info(
            "Default address set successfully",
            extra={**log_context, "address_id": pk},
        )

        return self.success_response(
            data=UserAddressSerializer(address).data,
            message=_("Default address updated."),
        )


# ─── Delete Account ────────────────────────────────────────────────────────────
'''
class DeleteAccountView(BaseAPIView):
    """
    DELETE /api/accounts/me/delete/

    Hard delete the authenticated user's own account.

    Permissions:
        IsAuthenticated — user must be logged in.
        # NOTE: IsVerified not enforced here by design.
        # Unverified users should also be able to delete their account.
        # Add IsVerified here later if business rules change.

    Flow:
        1. Validate password confirmation format.
        2. Service validates password correctness.
        3. Service hard deletes user (CASCADE handles related data).
        4. Service dispatches goodbye email task.
        5. Return 200 confirmation.

    Success (200):
        Account deleted. Goodbye email dispatched async.

    Errors:
        400 — Password field missing or blank.
        400 — Incorrect password confirmation.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = DeleteAccountSerializer

    def delete(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Account deletion failed — invalid request data",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Password confirmation is required."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError if password is incorrect.
        # Global exception handler converts it to correct response.
        delete_user_account(
            user=request.user,
            password=serializer.validated_data["password"],
        )

        logger.info(
            "User account deleted successfully",
            extra=log_context,
        )

        return self.success_response(
            message=_(
                "Your account has been permanently deleted. "
                "We are sad to see you go. "
                "You are always welcome back."
            ),
        )
    
'''


# apps/accounts/views.py — security views section

from apps.accounts.services.security_otp import (
    send_security_otp,
    verify_security_otp,
)
from apps.accounts.services.email_change import (
    request_email_change,
    confirm_email_change_otp,
)
from apps.accounts.services.change_password import change_user_password
from apps.accounts.services.account_deletion import delete_user_account


# ─── Send Security OTP ────────────────────────────────────────────────────────

class SendSecurityOTPView(BaseAPIView):
    """
    POST /api/accounts/security/send-otp/

    Sends 6-digit OTP to user's current email.
    Enforces 60-second resend cooldown.

    Permissions: IsAuthenticated
    """
    permission_classes = [IsAuthenticated]
    throttle_classes   = [AnonRateThrottle]
    serializer_class   = SendSecurityOTPSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return self.error_response(
                message=_("Invalid request."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        masked_email = send_security_otp(
            user    = request.user,
            purpose = serializer.validated_data["purpose"],
        )

        logger.info(
            "Security OTP sent",
            extra={**log_context, "purpose": serializer.validated_data["purpose"]},
        )

        return self.success_response(
            data    = {"masked_email": masked_email},
            message = _("Verification code sent to your email address."),
        )


# ─── Verify Security OTP ──────────────────────────────────────────────────────

class VerifySecurityOTPView(BaseAPIView):
    """
    POST /api/accounts/security/verify-otp/

    Verifies OTP and returns verification_token for sensitive action.

    Permissions: IsAuthenticated
    """
    permission_classes = [IsAuthenticated]
    serializer_class   = VerifySecurityOTPSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return self.error_response(
                message=_("Invalid request."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        verification_token = verify_security_otp(
            user     = request.user,
            purpose  = serializer.validated_data["purpose"],
            otp_code = serializer.validated_data["otp_code"],
        )

        logger.info(
            "Security OTP verified",
            extra={**log_context, "purpose": serializer.validated_data["purpose"]},
        )

        return self.success_response(
            data    = {"verification_token": verification_token},
            message = _("Identity verified successfully."),
        )


# ─── Change Password ───────────────────────────────────────────────────────────

class ChangePasswordView(BaseAPIView):
    """
    POST /api/accounts/change-password/

    Requires verification_token from OTP gate.
    No current_password needed — identity proven via OTP.

    Permissions: IsAuthenticated
    """
    permission_classes = [IsAuthenticated]
    serializer_class   = ChangePasswordSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Password change failed — validation error",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Password change failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        change_user_password(
            user               = request.user,
            new_password       = serializer.validated_data["new_password"],
            verification_token = str(serializer.validated_data["verification_token"]),
        )

        return self.success_response(
            message=_("Password changed successfully. Please log in again."),
        )


# ─── Email Change Request ──────────────────────────────────────────────────────

class EmailChangeRequestView(BaseAPIView):
    """
    POST /api/accounts/update-email/

    Requires verification_token from OTP gate.
    Sends OTP to new email address.

    Permissions: IsAuthenticated
    """
    permission_classes = [IsAuthenticated]
    serializer_class   = EmailChangeRequestSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Email change request failed — validation error",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Email change request failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        masked_new_email = request_email_change(
            user               = request.user,
            new_email          = serializer.validated_data["new_email"],
            verification_token = str(serializer.validated_data["verification_token"]),
        )

        return self.success_response(
            data    = {"masked_new_email": masked_new_email},
            message = _(
                "Verification code sent to your new email address. "
                "Enter the code to complete the change."
            ),
        )


# ─── Email Change Confirm ──────────────────────────────────────────────────────

class EmailChangeConfirmView(BaseAPIView):
    """
    POST /api/accounts/update-email/confirm/

    User enters OTP received at new email address.
    IsAuthenticated — user still has valid JWT here.
    Tokens blacklisted AFTER confirmation inside service.

    Permissions: IsAuthenticated
    """
    permission_classes = [IsAuthenticated]
    serializer_class   = EmailChangeConfirmSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Email change confirm failed — invalid input",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid verification code."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        confirm_email_change_otp(
            user     = request.user,
            otp_code = serializer.validated_data["otp_code"],
        )

        return self.success_response(
            message=_(
                "Email updated successfully. "
                "Please log in again with your new email address."
            ),
        )


# ─── Delete Account ────────────────────────────────────────────────────────────

class DeleteAccountView(BaseAPIView):
    """
    DELETE /api/accounts/me/delete/

    Requires verification_token from OTP gate.
    No password field — identity proven via OTP.

    Permissions: IsAuthenticated
    """
    permission_classes = [IsAuthenticated]
    serializer_class   = DeleteAccountSerializer

    def delete(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Account deletion failed — invalid request data",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Verification token is required."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        delete_user_account(
            user               = request.user,
            verification_token = str(serializer.validated_data["verification_token"]),
        )

        logger.info("User account deleted successfully", extra=log_context)

        return self.success_response(
            message=_(
                "Your account has been permanently deleted. "
                "We are sad to see you go. "
                "You are always welcome back."
            ),
        )




class SendPhoneOTPView(BaseAPIView):
    """
    POST /api/accounts/profile/phone/send-otp/

    Send a 6-digit OTP to the given phone number.
    Stores OTP in cache — valid for 5 minutes.

    Permissions: IsAuthenticated
    """

    permission_classes = [IsAuthenticated]
    serializer_class   = SendPhoneOTPSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Send OTP failed — invalid input",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid phone number."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        phone = serializer.validated_data["phone"]

        result = send_phone_otp(user_id=request.user.pk, phone=phone)

        logger.info(
            "OTP sent successfully",
            extra={**log_context, "phone": phone},
        )

        return self.success_response(
            data=result,
            message=_("OTP sent successfully."),
        )


class VerifyPhoneOTPView(BaseAPIView):
    """
    POST /api/accounts/profile/phone/verify-otp/

    Verify the OTP and mark phone as verified on the profile.
    On success — writes phone, is_phone_verified=True, phone_verified_at.

    Permissions: IsAuthenticated
    """

    permission_classes = [IsAuthenticated]
    serializer_class   = VerifyPhoneOTPSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Verify OTP failed — invalid input",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid request data."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        phone = serializer.validated_data["phone"]
        otp   = serializer.validated_data["otp"]

        success, error_msg = verify_phone_otp(
            user_id=request.user.pk,
            phone=phone,
            otp=otp,
        )

        if not success:
            # OTP expired / wrong code / phone mismatch — domain rule, not input error
            raise DomainError(
                error_msg,
                code=ErrorCode.OTP_INVALID,
                status_code=400,
            )

        UserProfile.objects.filter(user=request.user).update(
            phone=phone,
            is_phone_verified=True,
            phone_verified_at=timezone.now(),
        )

        logger.info(
            "Phone verified successfully",
            extra={**log_context, "phone": phone},
        )

        return self.success_response(
            message=_("Phone number verified successfully."),
        )
