from .settings import *  # noqa: F403,F401

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",  # noqa: F405
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# The application uses django.utils.timezone helpers in its tests. Keep test
# datetimes aware even though the legacy runtime setting is USE_TZ=False.
USE_TZ = True
