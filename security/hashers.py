from django.contrib.auth.hashers import PBKDF2PasswordHasher


class RecoveryCodeHasher(PBKDF2PasswordHasher):
    """For random 40-bit codes: checking eight of them must not take seconds."""

    algorithm = "recovery"
    iterations = 20_000
