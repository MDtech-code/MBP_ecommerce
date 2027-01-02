# apps/accounts/services/registration.py

"""
Registration service — the transactional core of account creation.

register_user() owns the atomic boundary: user + profile + cart +
verification token are created together or not at all. Email dispatch
happens AFTER commit (Phase 2) so a Celery outage can never roll back
an account.
"""
from __future__ import annotations

import logging

from django.db import IntegrityError, transaction

from apps.accounts.models import  User
from apps.accounts.tasks import send_verification_email_task
from apps.accounts.selectors.user_selectors import email_exists
from apps.accounts.selectors.token_selectors import create_verification_token
from apps.accounts.services._account_creation import create_account_relations
from apps.accounts.validators import clean_email,clean_full_name

from apps.core.error_codes import ErrorCode
from apps.core.exceptions import DomainError, ConflictError




logger = logging.getLogger(__name__)


def register_user(
    *,
    email: str,
    full_name: str,
    password: str,
) -> "User":

    
    
    email = clean_email(email)
    full_name = clean_full_name(full_name)
    log_context = {"email": email}

    def _email_exists_error():
        return ConflictError(
            "An account with this email already exists.",
            code=ErrorCode.EMAIL_ALREADY_EXISTS,
        )

    

    #! ── Phase 1: Atomic DB operations ─────────────────────────────────────────
    try:
        with transaction.atomic():

            #! Step 1: Create User
            try:
                if email_exists(email):
                    raise _email_exists_error()
                   
                
                user = User.objects.create_user(
                    email=email,
                    full_name=full_name,
                    password=password,
                )
            except IntegrityError:
                logger.warning(
                    "Duplicate email race condition during registration",
                    extra=log_context,
                )
                raise _email_exists_error()

            

            #! Step 2: Create UserProfile and Cart
            create_account_relations(user)
            logger.info(
             "UserProfile created for new user",
             extra={"user_id": user.id, **log_context},
         )
            logger.info(
                "Cart created",
                extra={**log_context, "user_id": user.id},
            )

            #! Step 3: Create EmailVerificationToken
            token_obj =create_verification_token(user)
            logger.info(
                "Verification token created",
                extra={**log_context, "user_id": user.id},
            )

    except DomainError:
        raise

    except Exception:
        logger.exception(
            "Unexpected error during registration transaction — "
            "all changes rolled back.",
            extra=log_context,
        )
        raise

    # ── Phase 2: dispatch email  ────────────────────────
    _dispatch_verification_email(
        user=user,
        token=token_obj.token,
        log_context=log_context,
    )

    return user

def _dispatch_verification_email(
    user:User,
    token: str,
    log_context: dict,
) -> None:
   
    try:
        send_verification_email_task.delay(user.id, str(token))
        logger.info(
            "Verification email task dispatched",
            extra={**log_context, "user_id": user.id},
        )
    except Exception:
        logger.exception(
            "Failed to dispatch verification email — "
            "user created but email not sent. "
            "Recovery via resend-verification endpoint.",
            extra={**log_context, "user_id": user.id},
        )