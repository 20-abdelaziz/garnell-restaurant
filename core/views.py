from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from menu.models import Category, Dish
from security.throttle import rate_limit

from .forms import ContactForm
from .models import Faq


def home(request):
    dishes = list(Dish.objects.on_menu().with_favourites(request.user))
    return render(
        request,
        "core/home.html",
        {
            "dishes": dishes,
            "featured": [d for d in dishes if d.is_featured][:4],
            "categories": Category.objects.with_dishes(),
        },
    )


def about(request):
    return render(
        request,
        "core/about.html",
        {"dish_count": Dish.objects.on_menu().count()},
    )


@rate_limit("contact", 5, 3600)
def contact(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {"name": request.user.get_full_name(), "email": request.user.email}
    form = ContactForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        if not form.cleaned_data["website"]:
            form.instance.user = request.user if request.user.is_authenticated else None
            form.save()
        messages.success(request, _("Thanks, your message is with our team."))
        return redirect("core:contact")
    return render(
        request,
        "core/contact.html",
        {"form": form, "faqs": Faq.objects.filter(is_published=True).translated()},
    )
