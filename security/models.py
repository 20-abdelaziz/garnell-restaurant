import secrets

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from . import totp

RECOVERY_CODES = 8


class SecurityEvent(models.Model):
    """Append-only log of what happened to accounts. Also what login throttling counts."""

    class Kind(models.TextChoices):
        LOGIN = "login", _("Logged in")
        LOGIN_FAILED = "login_failed", _("Wrong password")
        LOGIN_BLOCKED = "login_blocked", _("Login blocked after too many attempts")
        CODE_FAILED = "code_failed", _("Wrong verification code")
        PASSWORD_CHANGED = "password_changed", _("Password changed")
        EMAIL_CHANGED = "email_changed", _("Email changed")
        TWO_FACTOR_ON = "2fa_on", _("Two-step login turned on")
        TWO_FACTOR_OFF = "2fa_off", _("Two-step login turned off")
        RECOVERY_USED = "recovery_used", _("Recovery code used")
        SIGNED_OUT_OTHERS = "signed_out_others", _("Signed out of other devices")

    kind = models.CharField(max_length=20, choices=Kind.choices)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="security_events",
    )
    # A keyed hash, not the text: people sometimes type their password as the username.
    login_hash = models.CharField(max_length=64, blank=True)
    ip = models.GenericIPAddressField(null=True)
    device = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["login_hash", "kind", "created_at"]),
            models.Index(fields=["ip", "kind", "created_at"]),
            models.Index(fields=["user", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} ({self.created_at:%Y-%m-%d %H:%M})"


class TwoFactor(models.Model):
    """A user's authenticator app. It counts only once a first code has been confirmed."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor"
    )
    secret = models.CharField(max_length=32, default=totp.new_secret)
    is_confirmed = models.BooleanField(default=False)
    last_step = models.BigIntegerField(default=0)

    class Meta:
        verbose_name_plural = "two-factor devices"

    def __str__(self):
        return str(self.user)

    @classmethod
    def active_for(cls, user):
        return cls.objects.filter(user=user, is_confirmed=True).first()

    def use_code(self, code):
        """Accept a code at most once, so one seen over a shoulder can't be replayed."""
        step = totp.matching_step(self.secret, code)
        if step is None:
            return False
        # The filter makes "not used yet" and "now used" one atomic statement.
        return bool(TwoFactor.objects.filter(pk=self.pk, last_step__lt=step).update(last_step=step))

    def use_recovery_code(self, code):
        code = code.replace("-", "").replace(" ", "").upper()
        with transaction.atomic():
            for stored in self.recovery_codes.select_for_update():
                if check_password(code, stored.code_hash):
                    stored.delete()
                    return True
        return False

    def new_recovery_codes(self):
        """Replace the recovery codes. The plain codes are returned once and never stored."""
        codes = [secrets.token_hex(5).upper() for _i in range(RECOVERY_CODES)]
        with transaction.atomic():
            self.recovery_codes.all().delete()
            RecoveryCode.objects.bulk_create(
                # Codes are random, so a fast salted hash is enough.
                RecoveryCode(two_factor=self, code_hash=make_password(c, hasher="recovery"))
                for c in codes
            )
        return [f"{c[:5]}-{c[5:]}" for c in codes]


class RecoveryCode(models.Model):
    two_factor = models.ForeignKey(
        TwoFactor, on_delete=models.CASCADE, related_name="recovery_codes"
    )
    code_hash = models.CharField(max_length=128)

    def __str__(self):
        return f"Recovery code of {self.two_factor}"
