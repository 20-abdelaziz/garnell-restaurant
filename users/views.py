from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from menu.models import Dish
from security.models import SecurityEvent, TwoFactor
from security.throttle import log_event, rate_limit
from security.views import begin_second_step, finish_login

from .forms import LoginForm, ProfileForm, RegisterForm


class LoginView(auth.LoginView):
    template_name = "users/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        user, remember = form.get_user(), form.cleaned_data["remember"]
        if TwoFactor.active_for(user):
            return begin_second_step(self.request, user, str(self.get_success_url()), remember)
        finish_login(self.request, user, remember)
        return redirect(self.get_success_url())


class PasswordChangeView(auth.PasswordChangeView):
    template_name = "users/form.html"
    success_url = reverse_lazy("security:overview")
    extra_context = {
        "title": gettext_lazy("Change password"),
        "submit": gettext_lazy("Save new password"),
    }

    def form_valid(self, form):
        response = super().form_valid(form)
        log_event(self.request, SecurityEvent.Kind.PASSWORD_CHANGED, user=self.request.user)
        messages.success(self.request, _("Your new password is saved."))
        return response


class PasswordResetView(auth.PasswordResetView):
    template_name = "users/form.html"
    email_template_name = "users/reset_email.txt"
    subject_template_name = "users/reset_subject.txt"
    success_url = reverse_lazy("users:login")
    extra_context = {
        "title": gettext_lazy("Reset your password"),
        "intro": gettext_lazy("Enter your email and we'll send you a link to choose a new one."),
        "submit": gettext_lazy("Send link"),
    }

    def form_valid(self, form):
        response = super().form_valid(form)
        # The same answer whether or not the account exists.
        messages.success(
            self.request, _("If that address has an account, a reset link is on its way.")
        )
        return response


class PasswordResetConfirmView(auth.PasswordResetConfirmView):
    template_name = "users/reset_confirm.html"
    success_url = reverse_lazy("users:login")

    def form_valid(self, form):
        response = super().form_valid(form)
        log_event(self.request, SecurityEvent.Kind.PASSWORD_CHANGED, user=self.user)
        messages.success(self.request, _("Your new password is saved."))
        return response


@rate_limit("register", 10, 3600)
def register(request):
    if request.user.is_authenticated:
        return redirect("users:account")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save(), backend="users.backends.UsernameOrEmailBackend")
        messages.success(request, _("Welcome! Your account is ready."))
        return redirect("menu:list")
    return render(
        request,
        "users/form.html",
        {
            "form": form,
            "title": _("Create an account"),
            "submit": _("Create account"),
            "is_register": True,
        },
    )


@login_required
def account(request):
    return render(
        request,
        "users/account.html",
        {
            "orders": request.user.orders.prefetch_related(
                Prefetch("items__dish", Dish.objects.translated())
            )[:10],
            "reservations": request.user.reservations.all()[:10],
            "favourites": Dish.objects.on_menu()
            .with_favourites(request.user)
            .filter(is_favourite=True),
        },
    )


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        if "email" in form.changed_data:
            log_event(request, SecurityEvent.Kind.EMAIL_CHANGED, user=request.user)
        messages.success(request, _("Your details are saved."))
        return redirect("users:account")
    return render(
        request,
        "users/form.html",
        {"form": form, "title": _("Your details"), "submit": _("Save details")},
    )
