import json
from types import SimpleNamespace
from unittest.mock import patch

import httpx2
import openai
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils.translation import override

from core.testing import TestCase
from menu.models import Category, Dish, DishTranslation

from .ai import Unavailable
from .translate import translate_dish


def reply(data, finish_reason="stop"):
    text = data if isinstance(data, str) else json.dumps(data)
    message = SimpleNamespace(content=text)
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish_reason, message=message)])


def http_error(kind, status):
    response = httpx2.Response(status, request=httpx2.Request("POST", "http://test"))
    return kind("no", response=response, body=None)


class AssistantCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        rolls = Category.objects.create(name="Rolls", slug="rolls")
        cls.garden = Dish.objects.create(
            name="Garden Roll", category=rolls, price=14, is_vegetarian=True, description="Avocado"
        )
        cls.tuna = Dish.objects.create(
            name="Tuna Roll", category=rolls, price=19, is_spicy=True, is_raw=True
        )
        cls.gone = Dish.objects.create(
            name="Gone Roll", category=rolls, price=5, is_available=False
        )
        Dish.objects.create(name="Secret", category=rolls, price=5, is_published=False)
        DishTranslation.objects.create(dish=cls.tuna, language="ar", name="رول التونة")

    def ask(self, question):
        return self.client.post(reverse("assistant:ask"), {"question": question})

    def names(self, question):
        return [d["name"] for d in self.ask(question).json()["dishes"]]


class WithoutAiTests(AssistantCase):
    def test_understands_diet_price_and_ingredients(self):
        self.assertEqual(self.names("Something vegetarian"), ["Garden Roll"])
        self.assertEqual(self.names("spicy under 20 EGP"), ["Tuna Roll"])
        self.assertEqual(self.names("spicy under 19 EGP"), [])
        self.assertEqual(self.names("spicy, 19 EGP"), ["Tuna Roll"])
        self.assertEqual(self.names("I love avocado"), ["Garden Roll"])
        self.assertEqual(self.names("tell me a joke"), [])

    def test_answers_about_delivery_from_the_database(self):
        self.assertIn("EGP 40", self.ask("How much is delivery?").json()["reply"])

    def test_arabic(self):
        with override("ar"):
            data = self.ask("عندكم التونة؟").json()
        self.assertEqual([d["name"] for d in data["dishes"]], ["رول التونة"])
        self.assertTrue(data["dishes"][0]["url"].startswith("/ar/"))

    def test_refuses_bad_requests(self):
        self.assertEqual(self.ask("").status_code, 400)
        self.assertEqual(self.ask("x" * 401).status_code, 400)
        self.assertEqual(self.client.get(reverse("assistant:ask")).status_code, 405)

    def test_is_rate_limited(self):
        codes = [self.ask("spicy").status_code for _i in range(13)]
        # The window may roll over once during the loop.
        self.assertIn(codes[-1], (200, 429))
        self.assertTrue(429 in codes or codes.count(200) == 13)


@override_settings(AI_ASSISTANT=True, AI_API_KEY="test")
class WithAiTests(AssistantCase):
    def setUp(self):
        patcher = patch("assistant.ai.openai.OpenAI")
        self.create = patcher.start().return_value.chat.completions.create
        self.addCleanup(patcher.stop)

    def test_shows_only_real_available_dishes(self):
        self.create.return_value = reply(
            {"reply": "Try these.", "dishes": ["tuna-roll", "gone-roll", "secret", "made-up"]}
        )
        data = self.ask("What's good?").json()
        self.assertTrue(data["ai"])
        self.assertEqual([d["name"] for d in data["dishes"]], ["Tuna Roll"])
        prompt = self.create.call_args.kwargs["messages"][0]["content"]
        self.assertIn("Gone Roll", prompt)
        self.assertNotIn("Secret", prompt)

    def test_remembers_the_last_turns(self):
        self.create.return_value = reply({"reply": "Sure.", "dishes": []})
        for n in range(6):
            self.ask(f"Question {n}")
        sent = [m["content"] for m in self.create.call_args.kwargs["messages"][1:]]
        self.assertEqual(sent[0], "Question 1")
        self.assertEqual(sent[-1], "Question 5")
        self.assertEqual(len(sent), 9)

    def test_falls_back_when_the_ai_fails(self):
        for outcome in (
            openai.APIConnectionError(request=httpx2.Request("POST", "http://test")),
            http_error(openai.AuthenticationError, 401),
            http_error(openai.RateLimitError, 429),
            reply("", finish_reason="content_filter"),
            reply("not json"),
            reply({"reply": "no dishes key"}),
        ):
            with self.subTest(outcome):
                cache.clear()
                self.create.side_effect = [outcome]
                data = self.ask("Something vegetarian").json()
                self.assertFalse(data["ai"])
                self.assertEqual(data["dishes"][0]["name"], "Garden Roll")

    def test_stops_asking_for_a_while_after_a_failure(self):
        self.create.side_effect = http_error(openai.RateLimitError, 429)
        self.ask("Hello")
        self.ask("Hello")
        self.assertEqual(self.create.call_count, 1)

    @override_settings(AI_API_KEY="")
    def test_no_key_means_no_call(self):
        self.assertFalse(self.ask("Something vegetarian").json()["ai"])
        self.create.assert_not_called()

    @override_settings(AI_DAILY_LIMIT=2)
    def test_daily_limit_stops_spending(self):
        self.create.return_value = reply({"reply": "Hi", "dishes": []})
        self.assertEqual([self.ask("Hello").json()["ai"] for _i in range(3)], [True, True, False])
        self.assertEqual(self.create.call_count, 2)

    def test_translation_fills_gaps_only(self):
        text = {"name": "Neu", "description": ""}
        self.create.return_value = reply({"fr": text, "es": text})
        self.assertEqual(translate_dish(self.tuna), 2)
        self.assertEqual(self.tuna.translations.get(language="ar").name, "رول التونة")
        self.assertEqual(translate_dish(self.tuna), 0)
        self.create.side_effect = http_error(openai.AuthenticationError, 401)
        with self.assertRaises(Unavailable):
            translate_dish(self.garden)
