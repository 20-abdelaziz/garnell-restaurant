from django import forms
from django.http import JsonResponse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core.formatting import money
from security.throttle import rate_limit

from .waiter import answer

HISTORY = "assistant_history"
TURNS_KEPT = 4


class QuestionForm(forms.Form):
    question = forms.CharField(max_length=400)


@require_POST
@rate_limit("assistant", 12, 60)
def ask(request):
    form = QuestionForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"error": _("Write a question of up to 400 characters.")}, status=400)
    question = form.cleaned_data["question"]
    history = request.session.get(HISTORY, [])
    reply, dishes, by_ai = answer(question, history)
    # Only the last few turns, only in the visitor's own session.
    request.session[HISTORY] = [*history, [question, reply]][-TURNS_KEPT:]
    return JsonResponse(
        {
            "reply": reply,
            "ai": by_ai,
            "dishes": [
                {
                    "id": d.pk,
                    "name": d.label,
                    "price": money(d.price),
                    "url": d.get_absolute_url(),
                    "image": d.image_url,
                }
                for d in dishes
            ],
        }
    )
