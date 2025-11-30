"""
Django settings for task_analyzer project.
Generated/edited for local development to work with the Smart Task Analyzer frontend.
"""

from pathlib import Path
import os

# BASE_DIR points to backend/ (assuming this file is backend/task_analyzer/settings.py)
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
# For dev, we allow overriding via environment variable
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "change-me-to-a-secure-key-for-production")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# Allow all hosts for local dev
ALLOWED_HOSTS = ["*"]

# Application definition
INSTALLED_APPS = [
    # local / third-party apps (cors + rest framework)
    "corsheaders",                   # must be before CommonMiddleware in MIDDLEWARE
    "rest_framework",

    # Django contrib apps (minimal set for this project)
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",

    # your app(s)
    "tasks",
]

MIDDLEWARE = [
    # CorsMiddleware should be as high as possible, before CommonMiddleware
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",

    # minimal middleware needed for dev
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Root URL conf
ROOT_URLCONF = "task_analyzer.urls"

# Templates - not heavily used in API-only project but keep minimal config
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],  # add template dirs if you have server-rendered pages
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "task_analyzer.wsgi.application"

# Database - sqlite for local dev
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Password validation - keep defaults (not used if no auth)
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internationalization
# Set timezone to Asia/Kolkata for your environment if you prefer; UTC is also fine.
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_L10N = True
USE_TZ = True

# Static files (served by runserver in dev)
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

# REST framework - basic defaults
REST_FRAMEWORK = {
    # add config if you have authentication / throttling requirements
}

# CORS settings (development)
# Allow frontend (http://127.0.0.1:8001) and any origin for quick testing.
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

# Optional: if you'd rather allow only the frontend origin, replace above with:
# CORS_ALLOWED_ORIGINS = ["http://127.0.0.1:8001"]

# Logging - keep simple so server tracebacks are printed to console
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "root": {
        "handlers": ["console"],
        "level": "DEBUG" if DEBUG else "INFO",
    },
}
