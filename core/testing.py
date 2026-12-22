from django import test
from django.core.cache import cache
from django.utils import translation


@test.override_settings(
    AI_ASSISTANT=False,  # tests never call the real API
    # The real hasher is slow on purpose, which only wastes time here.
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
        "security.hashers.RecoveryCodeHasher",
    ],
)
class TestCase(test.TestCase):
    """Starts every test with an empty cache, so nothing leaks between tests."""

    def _pre_setup(self):
        super()._pre_setup()
        cache.clear()
        translation.activate("en")  # a request leaves its language active
