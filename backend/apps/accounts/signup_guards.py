"""Rate limits and email verification helpers for public signup."""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone
from rest_framework.exceptions import Throttled, ValidationError

logger = logging.getLogger(__name__)

# Soft defaults suitable for Kenya SaaS launch
MAX_SIGNUPS_PER_IP_PER_HOUR = int(getattr(settings, "SIGNUP_MAX_PER_IP_HOUR", 8))
MAX_SIGNUPS_PER_EMAIL_PER_DAY = int(getattr(settings, "SIGNUP_MAX_PER_EMAIL_DAY", 3))
EMAIL_VERIFICATION_REQUIRED = bool(getattr(settings, "EMAIL_VERIFICATION_REQUIRED", False))


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR") or ""
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    return request.META.get("REMOTE_ADDR") or "unknown"


def enforce_signup_rate_limits(request, email: str) -> None:
    """Raise Throttled if this IP or email is signing up too often."""
    ip = client_ip(request)
    email_key = (email or "").strip().lower()
    ip_cache_key = f"signup:ip:{ip}"
    email_cache_key = f"signup:email:{hashlib.sha256(email_key.encode()).hexdigest()[:32]}"

    ip_count = cache.get(ip_cache_key, 0) or 0
    if ip_count >= MAX_SIGNUPS_PER_IP_PER_HOUR:
        raise Throttled(detail="Too many signups from this network. Try again in an hour.")

    email_count = cache.get(email_cache_key, 0) or 0
    if email_count >= MAX_SIGNUPS_PER_EMAIL_PER_DAY:
        raise Throttled(detail="Too many signup attempts for this email. Try again tomorrow.")

    cache.set(ip_cache_key, ip_count + 1, timeout=3600)
    cache.set(email_cache_key, email_count + 1, timeout=86400)


def issue_email_verification(user) -> str:
    """Create a verification token; send email when SMTP is configured."""
    token = secrets.token_urlsafe(32)
    user.email_verification_token = token
    user.email_verification_sent_at = timezone.now()
    # Auto-verify when mail is not configured (dev / early deploy)
    mail_configured = bool(getattr(settings, "EMAIL_HOST_USER", "") or getattr(settings, "DEFAULT_FROM_EMAIL", ""))
    require = EMAIL_VERIFICATION_REQUIRED and mail_configured
    if not require:
        user.email_verified = True
        user.email_verification_token = ""
    else:
        user.email_verified = False
    user.save(
        update_fields=[
            "email_verified",
            "email_verification_token",
            "email_verification_sent_at",
        ]
    )

    if require and token:
        frontend = getattr(settings, "FRONTEND_URL", "https://getaxe-school-erp.netlify.app").rstrip("/")
        link = f"{frontend}/verify-email?token={token}&email={user.email}"
        try:
            send_mail(
                subject="Verify your GETAXE school account",
                message=(
                    f"Hello {user.first_name or 'there'},\n\n"
                    f"Confirm your email by opening this link:\n{link}\n\n"
                    "If you did not create an account, ignore this message.\n"
                ),
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None)
                or getattr(settings, "EMAIL_HOST_USER", None),
                recipient_list=[user.email],
                fail_silently=True,
            )
        except Exception as exc:
            logger.warning("Verification email failed: %s", exc)
    return token


def verify_email_token(email: str, token: str) -> bool:
    from apps.accounts.models import User

    email = (email or "").strip().lower()
    token = (token or "").strip()
    if not email or not token:
        raise ValidationError({"detail": "Email and token are required."})
    user = User.objects.filter(email__iexact=email).first()
    if not user or not user.email_verification_token or user.email_verification_token != token:
        raise ValidationError({"detail": "Invalid or expired verification link."})
    # 48h expiry
    if user.email_verification_sent_at and user.email_verification_sent_at < timezone.now() - timedelta(hours=48):
        raise ValidationError({"detail": "Verification link expired. Request a new one."})
    user.email_verified = True
    user.email_verification_token = ""
    user.save(update_fields=["email_verified", "email_verification_token"])
    return True
