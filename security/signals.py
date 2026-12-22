from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from .models import SecurityEvent
from .throttle import log_event


@receiver(user_logged_in)
def record_login(request, user, **kwargs):
    if request is not None:
        log_event(request, SecurityEvent.Kind.LOGIN, user=user)


@receiver(user_login_failed)
def record_failure(credentials, request=None, **kwargs):
    if request is not None:
        login = str(credentials.get("username") or "")
        log_event(request, SecurityEvent.Kind.LOGIN_FAILED, login=login)
