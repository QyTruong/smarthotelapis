from .settings import *  # noqa: F401,F403

# In-memory SQLite so automation tests do not depend on MySQL.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Fast password hashing for tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Capture emails in memory instead of sending them.
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
EMAIL_HOST_USER = "hotel@example.com"

# Dummy payment settings; payment gateways are mocked in tests.
STRIPE_SECRET_KEY = "sk_test_dummy"
STRIPE_PUBLISHABLE_KEY = "pk_test_dummy"
STRIPE_WEBHOOK_SECRET = "whsec_dummy"
FRONTEND_PAYMENT_SUCCESS_URL = "http://localhost:5173/payment/success"
FRONTEND_PAYMENT_CANCEL_URL = "http://localhost:5173/payment/cancel"
