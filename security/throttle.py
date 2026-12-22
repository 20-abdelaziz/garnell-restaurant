"""Slows down guessing and flooding."""

import hashlib
import time
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext as _

from core.http import wants_json

from .devices import device_name
from .models import SecurityEvent

WINDOW = timedelta(minutes=15)
MAX_PER_ACCOUNT_AND_IP = 5
MAX_PER_IP = 25
MAX_PER_ACCOUNT = 50  # many addresses attacking one account
MAX_CODES = 5


def client_ip(request):
    """The visitor's address. Forwarded headers count only behind our own proxy."""
    if settings.TRUST_PROXY:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            # The last entry was added by our proxy; earlier ones can be forged.
            return forwarded.rsplit(",", 1)[-1].strip()
    return request.META.get("REMOTE_ADDR") or None


def login_hash(login):
    return salted_hmac("security.login", login.strip().lower(), algorithm="sha256").hexdigest()


def log_event(request, kind, user=None, login=""):
    return SecurityEvent.objects.create(
        kind=kind,
        user=user,
        login_hash=login_hash(login) if login else "",
        ip=client_ip(request),
        device=device_name(request.META.get("HTTP_USER_AGENT", "")),
    )


def login_is_blocked(request, login):
    recent = SecurityEvent.objects.filter(
        kind=SecurityEvent.Kind.LOGIN_FAILED, created_at__gte=timezone.now() - WINDOW
    )
    ip, account = client_ip(request), recent.filter(login_hash=login_hash(login))
    return (
        account.filter(ip=ip).count() >= MAX_PER_ACCOUNT_AND_IP
        or recent.filter(ip=ip).count() >= MAX_PER_IP
        or account.count() >= MAX_PER_ACCOUNT
    )


def codes_are_blocked(user):
    return (
        SecurityEvent.objects.filter(
            user=user,
            kind=SecurityEvent.Kind.CODE_FAILED,
            created_at__gte=timezone.now() - WINDOW,
        ).count()
        >= MAX_CODES
    )


def rate_limit(name, limit, seconds):
    """Allow ``limit`` POSTs per visitor in each window of ``seconds``."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method != "POST" or not settings.RATE_LIMITS:
                return view(request, *args, **kwargs)
            who = hashlib.sha256(str(client_ip(request)).encode()).hexdigest()[:16]
            key = f"rate:{name}:{who}:{int(time.time()) // seconds}"
            cache.add(key, 0, seconds)
            try:
                used = cache.incr(key)
            except ValueError:  # expired between the two calls
                used = 1
            if used <= limit:
                return view(request, *args, **kwargs)
            text = _("Too many attempts. Please wait a little and try again.")
            if wants_json(request):
                response = JsonResponse({"error": text}, status=429)
            else:
                response = render(request, "429.html", {"text": text}, status=429)
            response["Retry-After"] = str(seconds)
            return response

        return wrapper

    return decorator
