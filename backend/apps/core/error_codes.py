# apps/core/error_codes.py
from __future__ import annotations


class ErrorCode:
    """
    Centralized registry of all machine-readable error codes.

    Rules:
        - Every custom error raised ANYWHERE in the project
          must use a code defined here. No string literals at raise sites.
        - Names are SCREAMING_SNAKE_CASE constants.
        - Values are snake_case strings — these go to the frontend as-is.
        - Group codes by domain with a comment block.
        - Never delete a code — deprecate it with a comment instead.
        - Frontend switches on these values, so treat them as a public API.
          Changing a value is a breaking change.
    """

    # ── Authentication ────────────────────────────────────────────────────────
    INVALID_CREDENTIALS          = "invalid_credentials"
    EMAIL_NOT_VERIFIED           = "email_not_verified"
    ACCOUNT_DISABLED             = "account_disabled"
    ACCOUNT_INACTIVE             = "account_inactive"
    SESSION_EXPIRED              = "session_expired"
    TOKEN_INVALID                = "token_invalid"
    TOKEN_EXPIRED                = "token_expired"
    SOCIAL_AUTH_FAILED           ="social_auth_failed"

    # ── OTP ───────────────────────────────────────────────────────────────────
    OTP_RESEND_COOLDOWN          = "otp_resend_cooldown"
    OTP_NOT_FOUND                = "otp_not_found"
    OTP_EXPIRED                  = "otp_expired"
    OTP_INVALID                  = "otp_invalid"
    OTP_ATTEMPTS_EXCEEDED        = "otp_attempts_exceeded"

    # ── Verified Session ──────────────────────────────────────────────────────
    VERIFICATION_SESSION_INVALID = "verification_session_invalid"
    VERIFICATION_SESSION_EXPIRED = "verification_session_expired"

    # ── Social Auth ───────────────────────────────────────────────────────────
    UNSUPPORTED_AUTH_PROVIDER    = "unsupported_auth_provider"
    INVALID_SOCIAL_TOKEN         = "invalid_social_token"
    AUTH_PROVIDER_UNREACHABLE    = "auth_provider_unreachable"
    SOCIAL_EMAIL_NOT_VERIFIED    = "social_email_not_verified"
    SOCIAL_EMAIL_MISSING         = "social_email_missing"

    # ── Registration / Email ──────────────────────────────────────────────────
    EMAIL_ALREADY_EXISTS         = "email_already_exists"
    EMAIL_INVALID_FORMAT         = "email_invalid_format"

    # ── User / Profile ────────────────────────────────────────────────────────
    INVALID_FULL_NAME            = "invalid_full_name"
    INVALID_PHONE                = "invalid_phone"
    INVALID_DATE_OF_BIRTH        = "invalid_date_of_birth"
    INVALID_ADDRESS              = "invalid_address"

    # ── Password ──────────────────────────────────────────────────────────────
    PASSWORD_TOO_WEAK            = "password_too_weak"
    PASSWORD_MISMATCH            = "password_mismatch"
    PASSWORD_SAME_AS_OLD         = "password_same_as_old"

    # ── File Upload ───────────────────────────────────────────────────────────
    INVALID_IMAGE_SIZE           = "invalid_image_size"
    INVALID_IMAGE_TYPE           = "invalid_image_type"

    # ── Cart ──────────────────────────────────────────────────────────────────
    CART_EMPTY                   = "cart_empty"
    CART_QUANTITY_EXCEEDS_STOCK  = "cart_quantity_exceeds_stock"

    # ── Coupons ───────────────────────────────────────────────────────────────
    COUPON_INVALID               = "coupon_invalid"
    COUPON_EXPIRED               = "coupon_expired"
    COUPON_ALREADY_USED          = "coupon_already_used"
    COUPON_LIMIT_REACHED         = "coupon_limit_reached"
    COUPON_NOT_APPLIED           = "coupon_not_applied"

    # ── Orders ────────────────────────────────────────────────────────────────
    PRODUCT_UNAVAILABLE          = "product_unavailable"
    INSUFFICIENT_STOCK           = "insufficient_stock"
    PAYMENT_METHOD_UNAVAILABLE   = "payment_method_unavailable"
    ORDER_NOT_CANCELLABLE        = "order_not_cancellable"

    # ── Logistics ─────────────────────────────────────────────────────────────
    ORDER_NOT_CONFIRMED          = "order_not_confirmed"
    SHIPMENT_ALREADY_EXISTS      = "shipment_already_exists"
    TRACKING_NUMBER_EXISTS       = "tracking_number_exists"
    INVALID_SHIPMENT_TRANSITION  = "invalid_shipment_transition"
    SHIPMENT_NOT_FOUND           = "shipment_not_found"
    COURIER_API_TIMEOUT          = "courier_api_timeout"
    SETTLEMENT_ALREADY_EXISTS    = "settlement_already_exists"
    ORDER_HAS_NO_SHIPMENT        = "order_has_no_shipment"

    # ── Logistics / Settlement ──────────────────────────────────────────────────
    SETTLEMENT_ALREADY_EXISTS     = "settlement_exists"
    SETTLEMENT_ALREADY_RECONCILED = "settlement_already_reconciled"
    SHIPMENT_NOT_DELIVERED        = "shipment_not_delivered"
    SHIPMENT_ALREADY_SETTLED      = "shipment_already_settled"
    # ── Logistics / courier ──────────────────────────────────────────────────
    COURIER_API_NOT_CONFIGURED = "courier_api_not_configured"
    COURIER_API_TIMEOUT        = "courier_api_timeout"
    COURIER_API_ERROR          = "courier_api_error"
    # ── Reviews ─────────────────────────────────────────────────────────────────
# Owner: apps.reviews
    ORDER_NOT_DELIVERED    = "order_not_delivered"
    REVIEW_ALREADY_EXISTS  = "review_already_exists"
    CANNOT_VOTE_OWN_REVIEW = "cannot_vote_own_review"
    REVIEW_NOT_APPROVED    = "review_not_approved"
    # ── Returns ───────────────────────────────────────────────────────────────
    # Owner: apps.returns
    RETURN_WINDOW_EXPIRED          = "return_window_expired"
    RETURN_ALREADY_EXISTS          = "return_already_exists"
    PHOTOS_REQUIRED                = "photos_required"
    RETURN_NOT_APPROVED            = "return_not_approved"
    REFUND_EXCEEDS_ORIGINAL        = "refund_exceeds_original"
    # ── Payments ──────────────────────────────────────────────────────────────────
    # Owner: apps.payments
    ORDER_NOT_PAYABLE              = "order_not_payable"
    INVALID_GATEWAY                = "invalid_gateway"
    PAYMENT_ALREADY_SUCCESS        = "payment_already_success"
    PAYMENT_GATEWAY_TIMEOUT        = "payment_gateway_timeout"
    PAYMENT_GATEWAY_ERROR          = "payment_gateway_error"
    PAYMENT_GATEWAY_NOT_CONFIGURED = "payment_gateway_not_configured"
    # ── Wishlist ──────────────────────────────────────────────────────────────
    # Owner: apps.wishlist
    WISHLIST_ITEM_ALREADY_EXISTS = "wishlist_item_already_exists"
    WISHLIST_ITEM_NOT_FOUND      = "wishlist_item_not_found"
    

    

    # ── Top-level category codes (go into errors.code) ───────────────────────
    # These describe WHAT KIND of error occurred, not the specific cause.
    # The specific cause lives in errors.non_fields.code.
    # exceptions.py prefers the exception's own family name and falls back
    # to _status_to_error_code() only when the exception declares nothing.
    VALIDATION_ERROR             = "validation_error"
    AUTHENTICATION_ERROR         = "authentication_error"
    PERMISSION_ERROR             = "permission_error"
    NOT_FOUND                    = "not_found"
    RATE_LIMIT_EXCEEDED          = "rate_limit_exceeded"
    SERVER_ERROR                 = "server_error"
    METHOD_NOT_ALLOWED           = "method_not_allowed"
    CONFLICT_ERROR               = "conflict_error"
    BAD_REQUEST                  = "bad_request"
    DOMAIN_ERROR                 = "domain_error"
    UNPROCESSABLE_ENTITY_ERROR   = "unprocessable_entity_error"
    PARSE_ERROR                  = "parse_error"
    UNSUPPORTED_MEDIA_TYPE       = "unsupported_media_type"
    NOT_ACCEPTABLE               = "not_acceptable"
# # apps/core/error_codes.py
# from __future__ import annotations


# class ErrorCode:
#     """
#     Centralized registry of all machine-readable error codes.

#     Rules:
#         - Every custom error raised ANYWHERE in the project
#           must use a code defined here. No string literals at raise sites.
#         - Names are SCREAMING_SNAKE_CASE constants.
#         - Values are snake_case strings — these go to the frontend as-is.
#         - Group codes by domain with a comment block.
#         - Never delete a code — deprecate it with a comment instead.
#         - Frontend switches on these values, so treat them as a public API.
#           Changing a value is a breaking change.

#     Usage (backend):
#         from apps.core.error_codes import ErrorCode

#         raise serializers.ValidationError(
#             detail=_("An account with this email already exists."),
#             code=ErrorCode.EMAIL_ALREADY_EXISTS,
#         )

#     Usage (frontend):
#         if (errors?.non_fields?.code === ErrorCode.EMAIL_NOT_VERIFIED) {
#             // show resend button
#         }
#     """

#     # ── Authentication ────────────────────────────────────────────────────────
#     INVALID_CREDENTIALS     = "invalid_credentials"
#     EMAIL_NOT_VERIFIED      = "email_not_verified"
#     ACCOUNT_DISABLED        = "account_disabled"
#     ACCOUNT_INACTIVE        = "account_inactive"
#     SESSION_EXPIRED         = "session_expired"
#     TOKEN_INVALID           = "token_invalid"
#     TOKEN_EXPIRED           = "token_expired"
    
    
#     # ── OTP ───────────────────────────────────────────────────────────────────
#     OTP_RESEND_COOLDOWN          = "otp_resend_cooldown"
#     OTP_NOT_FOUND                = "otp_not_found"
#     OTP_EXPIRED                  = "otp_expired"
#     OTP_INVALID                  = "otp_invalid"
#     OTP_ATTEMPTS_EXCEEDED        = "otp_attempts_exceeded"

#     # ── Verified Session ──────────────────────────────────────────────────────
#     VERIFICATION_SESSION_INVALID = "verification_session_invalid"
#     VERIFICATION_SESSION_EXPIRED = "verification_session_expired"

#     # ── Social Auth ───────────────────────────────────────────────────────────
#     UNSUPPORTED_AUTH_PROVIDER    = "unsupported_auth_provider"
#     INVALID_SOCIAL_TOKEN         = "invalid_social_token"
#     AUTH_PROVIDER_UNREACHABLE    = "auth_provider_unreachable"
#     SOCIAL_EMAIL_NOT_VERIFIED    = "social_email_not_verified"
#     SOCIAL_EMAIL_MISSING         = "social_email_missing"
#     ACCOUNT_INACTIVE             = "account_inactive"
    

#     # ── Registration / Email ──────────────────────────────────────────────────
#     EMAIL_ALREADY_EXISTS    = "email_already_exists"
#     EMAIL_INVALID_FORMAT    = "email_invalid_format"

#     # ── User / Profile ────────────────────────────────────────────────────────
#     INVALID_FULL_NAME       = "invalid_full_name"
#     INVALID_PHONE           = "invalid_phone"
#     INVALID_DATE_OF_BIRTH   = "invalid_date_of_birth"
#     INVALID_ADDRESS         = "invalid_address"

#     # ── Password ──────────────────────────────────────────────────────────────
#     PASSWORD_TOO_WEAK       = "password_too_weak"
#     PASSWORD_MISMATCH       = "password_mismatch"
#     PASSWORD_SAME_AS_OLD    = "password_same_as_old"

#     # ── File Upload ───────────────────────────────────────────────────────────
#     INVALID_IMAGE_SIZE      = "invalid_image_size"
#     INVALID_IMAGE_TYPE      = "invalid_image_type"

#     # ── Top-level category codes (go into errors.code) ───────────────────────
#     # These describe WHAT KIND of error occurred, not the specific cause.
#     # Used by exceptions.py to populate the top-level errors.code field.
#     # Frontend branches on these to decide how to handle the error class,
#     # then reads non_fields.code for the specific cause.
#     VALIDATION_ERROR        = "validation_error"
#     AUTHENTICATION_ERROR    = "authentication_error"
#     PERMISSION_ERROR        = "permission_error"
#     NOT_FOUND               = "not_found"
#     RATE_LIMIT_EXCEEDED     = "rate_limit_exceeded"
#     SERVER_ERROR            = "server_error"
#     METHOD_NOT_ALLOWED      = "method_not_allowed"
#     CONFLICT_ERROR          = "conflict_error"      # 409 — valid state, operation refused
