import time

import segno
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render, resolve_url
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.debug import sensitive_post_parameters

from core.models import Restaurant

from . import totp
from .forms import CodeForm, PasswordConfirmForm
from .models import SecurityEvent, TwoFactor
from .throttle import codes_are_blocked, log_event

PENDING = "pending_login"
PENDING_SECONDS = 300


def begin_second_step(request, user, next_url, remember):
    """The password was right. Remember who it was, without logging them in yet."""
    request.session.cycle_key()
    request.session[PENDING] = {
        "user": user.pk,
        "backend": user.backend,
        "next": next_url,
        "remember": remember,
        "at": int(time.time()),
    }
    return redirect("security:verify")


def finish_login(request, user, remember, backend=None):
    login(request, user, backend=backend)
    request.session.set_expiry(settings.SESSION_COOKIE_AGE if remember else 0)


def verify(request):
    """Second login step: a code from the app, or a recovery code."""
    pending = request.session.get(PENDING)
    if not pending or time.time() - pending["at"] > PENDING_SECONDS:
        request.session.pop(PENDING, None)
        return redirect("users:login")
    user = get_user_model().objects.filter(pk=pending["user"], is_active=True).first()
    device = TwoFactor.active_for(user) if user else None
    if device is None:
        del request.session[PENDING]
        return redirect("users:login")

    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        code = form.cleaned_data["code"]
        if codes_are_blocked(user):
            form.add_error("code", _("Too many attempts. Please wait a little and try again."))
        else:
            is_code = device.use_code(code.replace(" ", ""))
            if is_code or device.use_recovery_code(code):
                if not is_code:
                    log_event(request, SecurityEvent.Kind.RECOVERY_USED, user=user)
                del request.session[PENDING]
                finish_login(request, user, pending["remember"], pending["backend"])
                return redirect(resolve_url(pending["next"]))
            log_event(request, SecurityEvent.Kind.CODE_FAILED, user=user)
            form.add_error("code", _("That code isn't right. Try the newest one in your app."))
    return render(
        request,
        "users/form.html",
        {
            "form": form,
            "title": gettext_lazy("Check it's you"),
            "intro": gettext_lazy(
                "Enter the 6-digit code from your authenticator app, or one of your recovery codes."
            ),
            "submit": gettext_lazy("Verify"),
        },
    )


@login_required
def overview(request):
    return render(
        request,
        "security/overview.html",
        {
            "two_factor": TwoFactor.active_for(request.user),
            "events": request.user.security_events.all()[:10],
            "form": PasswordConfirmForm(request.user),
        },
    )


@login_required
def two_factor_setup(request):
    device, _created = TwoFactor.objects.get_or_create(user=request.user)
    if device.is_confirmed:
        return redirect("security:overview")
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if codes_are_blocked(request.user):
            form.add_error("code", _("Too many attempts. Please wait a little and try again."))
        elif device.use_code(form.cleaned_data["code"].replace(" ", "")):
            TwoFactor.objects.filter(pk=device.pk).update(is_confirmed=True)
            log_event(request, SecurityEvent.Kind.TWO_FACTOR_ON, user=request.user)
            return render(
                request, "security/recovery_codes.html", {"codes": device.new_recovery_codes()}
            )
        else:
            log_event(request, SecurityEvent.Kind.CODE_FAILED, user=request.user)
            form.add_error("code", _("That code isn't right. Try the newest one in your app."))
    uri = totp.setup_uri(device.secret, request.user.get_username(), Restaurant.load().name)
    return render(
        request,
        "security/setup.html",
        {
            "form": form,
            "secret": device.secret,
            "qr": segno.make(uri).svg_data_uri(scale=5, border=3, light="#fff"),
        },
    )


def _confirm_password(request, title, intro, submit):
    """Returns (form, response): the response is set until the password is right."""
    form = PasswordConfirmForm(request.user, request.POST or None)
    if request.method == "POST" and not codes_are_blocked(request.user):
        if form.is_valid():
            return form, None
        log_event(request, SecurityEvent.Kind.CODE_FAILED, user=request.user)
    elif request.method == "POST":
        messages.error(request, _("Too many attempts. Please wait a little and try again."))
    context = {"form": form, "title": title, "intro": intro, "submit": submit}
    return form, render(request, "users/form.html", context)


@sensitive_post_parameters()
@login_required
def two_factor_off(request):
    _form, response = _confirm_password(
        request,
        _("Turn off two-step login"),
        _("Your account will be protected by your password alone."),
        _("Turn off"),
    )
    if response is None:
        TwoFactor.objects.filter(user=request.user).delete()
        log_event(request, SecurityEvent.Kind.TWO_FACTOR_OFF, user=request.user)
        messages.success(request, _("Two-step login is off."))
        response = redirect("security:overview")
    return response


@sensitive_post_parameters()
@login_required
def sign_out_others(request):
    form, response = _confirm_password(
        request,
        _("Sign out of other devices"),
        _("You stay logged in here. Everywhere else has to log in again."),
        _("Sign out others"),
    )
    if response is None:
        # Every session carries a fingerprint of the password hash. Hashing the same
        # password with a new salt therefore ends all of them, and we renew this one.
        request.user.set_password(form.cleaned_data["password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        log_event(request, SecurityEvent.Kind.SIGNED_OUT_OTHERS, user=request.user)
        messages.success(request, _("All other devices are signed out."))
        response = redirect("security:overview")
    return response


def admin_login(request):
    """The admin shares the site's login, so throttling and two-step login cover it too."""
    if request.user.is_authenticated:
        raise PermissionDenied
    return redirect(f"{resolve_url('users:login')}?{request.GET.urlencode()}")
