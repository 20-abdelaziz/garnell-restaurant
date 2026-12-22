from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils.translation import gettext_lazy as _

from security.models import SecurityEvent
from security.throttle import log_event, login_is_blocked

User = get_user_model()


class UniqueEmailMixin:
    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(_("An account with this email already exists."))
        return email


class RegisterForm(UniqueEmailMixin, UserCreationForm):
    email = forms.EmailField(
        label=_("Email"), widget=forms.EmailInput(attrs={"autocomplete": "email"})
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "first_name", "last_name", "email"]

    def clean_username(self):
        username = super().clean_username()
        if "@" in username:
            raise forms.ValidationError(
                _("Usernames can't contain @. Use the email field for your address.")
            )
        return username


class ProfileForm(UniqueEmailMixin, forms.ModelForm):
    email = forms.EmailField(label=_("Email"))
    password = forms.CharField(
        label=_("Current password"),
        required=False,
        strip=False,
        help_text=_("Only needed when you change your email."),
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    def clean(self):
        data = super().clean()
        # Whoever controls the email can reset the password, so a borrowed, unlocked
        # browser must not be enough to change it.
        if "email" in self.changed_data and not self._password_is_right(data):
            self.add_error("password", _("That isn't your current password."))
        return data

    def _password_is_right(self, data):
        return self.instance.check_password(data.get("password") or "")


class LoginForm(AuthenticationForm):
    remember = forms.BooleanField(label=_("Keep me logged in"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = _("Username or email")

    def clean(self):
        login = self.cleaned_data.get("username", "")
        # Checked before the password, so a blocked guesser learns nothing from it.
        if login and login_is_blocked(self.request, login):
            log_event(self.request, SecurityEvent.Kind.LOGIN_BLOCKED, login=login)
            raise forms.ValidationError(
                _("Too many attempts. Wait 15 minutes or reset your password.")
            )
        return super().clean()
