"""
Django settings for the Nexora Technologies portfolio (config project).
Secrets and environment-specific values come from the .env file
(or real environment variables). Nothing secret lives in this file.
"""

import math
import os
from email.headerregistry import AddressHeader
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import EmailValidator
from django.utils.csp import CSP

BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# .env loading (small built-in loader: no extra package to install)
# Real environment variables always win over values in the .env file.
# ---------------------------------------------------------------------------
def load_env_file(path):
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Environment switch. Defaults to PRODUCTION so a missing variable fails safe.
# ---------------------------------------------------------------------------
DJANGO_ENV = os.environ.get("DJANGO_ENV", "production").strip().lower()
IS_PRODUCTION = DJANGO_ENV == "production"


# ---------------------------------------------------------------------------
# Core security settings
# ---------------------------------------------------------------------------
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY is not set. Add it to your .env file."
    )

DEBUG = env_bool("DJANGO_DEBUG", False)
if IS_PRODUCTION and DEBUG:
    raise ImproperlyConfigured("DEBUG must be False when DJANGO_ENV=production.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")


# ---------------------------------------------------------------------------
# Applications
# (our own apps core / projects / contact are added as we create them)
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    # Our apps
    "apps.core",
    "apps.projects",
    "apps.contact",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csp",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ---------------------------------------------------------------------------
# Database (SQLite for development; PostgreSQL later for production)
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# ---------------------------------------------------------------------------
# Cache (used by contact form rate limiting)
# - Development: in-memory cache.
# - Production: shared DatabaseCache across all workers.
#   Requires running `python manage.py createcachetable` before deployment.
#   MAX_ENTRIES is the total cache capacity, not per visitor.
# ---------------------------------------------------------------------------
if IS_PRODUCTION:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "nexora_cache_table",
            "TIMEOUT": 3600,
            "OPTIONS": {
                "MAX_ENTRIES": 10000,
                "CULL_FREQUENCY": 3,
            },
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "nexora-dev-cache",
            "TIMEOUT": 3600,
        }
    }


# ---------------------------------------------------------------------------
# Passwords and sessions
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

SESSION_COOKIE_HTTPONLY = True          # JavaScript cannot read the session cookie
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8        # admin sessions expire after 8 hours
SESSION_EXPIRE_AT_BROWSER_CLOSE = True


# ---------------------------------------------------------------------------
# Security headers (safe in development and production)
# ---------------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"


# ---------------------------------------------------------------------------
# Content Security Policy (Django's built-in CSP support)
# Everything is restricted to our own domain. Three.js, fonts, the 3D model
# and audio will all be self-hosted, so no outside sources are allowed.
#   - nonce: inline scripts only run if they carry our per-request nonce
#   - blob: is needed by Three.js for textures and decoder workers
# ---------------------------------------------------------------------------
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CSP.NONCE],
    "style-src": [CSP.SELF],
    "img-src": [CSP.SELF, "data:", "blob:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "media-src": [CSP.SELF],
    "worker-src": [CSP.SELF, "blob:"],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}


# ---------------------------------------------------------------------------
# Production-only hardening (never active during local development)
# ---------------------------------------------------------------------------
if IS_PRODUCTION:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Start small; raise to 31536000 (1 year) once HTTPS is confirmed working.
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    # Only enable if your host terminates HTTPS in front of Django (a proxy).
    if env_bool("DJANGO_BEHIND_PROXY", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"   # filled by collectstatic at deployment


# ---------------------------------------------------------------------------
# Email
# - Development: console backend prints emails in the terminal.
# - Production: requires explicit SMTP host, syntactically valid non-localhost
#   sender email (syntax check only, not DNS/deliverability), valid port
#   (1-65535), positive timeout, and non-conflicting TLS/SSL flags.
# ---------------------------------------------------------------------------
_prod_email_validator = EmailValidator(
    message="Invalid email address syntax.",
    allowlist=[],
)


def _validate_prod_email(value, env_name):
    cleaned = value.strip()
    if not cleaned or any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ImproperlyConfigured(
            f"{env_name} must be a single-line email address in production."
        )
    parsed = AddressHeader.value_parser(cleaned)
    if parsed.all_defects or len(parsed.all_mailboxes) != 1 or len(parsed.addresses) != 1:
        raise ImproperlyConfigured(
            f"{env_name} must be a single syntactically valid email address in production."
        )
    mailbox = parsed.all_mailboxes[0]
    addr = mailbox.addr_spec or ""
    # Reject bare addresses with RFC comments/extra text and group syntax (e.g. "Group: a@b.c;").
    if mailbox.display_name is None:
        if cleaned != addr:
            raise ImproperlyConfigured(
                f"{env_name} must be a single syntactically valid email address in production."
            )
    elif not cleaned.endswith(f"<{addr}>"):
        raise ImproperlyConfigured(
            f"{env_name} must be a single syntactically valid email address in production."
        )
    try:
        _prod_email_validator(addr)
    except ValidationError as exc:
        raise ImproperlyConfigured(
            f"{env_name} must be a syntactically valid email address with a "
            f"non-localhost domain in production."
        ) from exc
    return cleaned


if IS_PRODUCTION:
    _email_host = os.environ.get("DJANGO_EMAIL_HOST", "").strip()
    if not _email_host:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_HOST is not set. Configure production SMTP settings "
            "before running with DJANGO_ENV=production."
        )

    DEFAULT_FROM_EMAIL = _validate_prod_email(
        os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", ""),
        "DJANGO_DEFAULT_FROM_EMAIL",
    )
    _raw_server_email = os.environ.get("DJANGO_SERVER_EMAIL", "").strip()
    SERVER_EMAIL = (
        _validate_prod_email(_raw_server_email, "DJANGO_SERVER_EMAIL")
        if _raw_server_email
        else DEFAULT_FROM_EMAIL
    )

    _email_use_ssl = env_bool("DJANGO_EMAIL_USE_SSL", False)
    _email_use_tls = env_bool("DJANGO_EMAIL_USE_TLS", not _email_use_ssl)
    if _email_use_tls and _email_use_ssl:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_USE_TLS and DJANGO_EMAIL_USE_SSL cannot both be True."
        )

    _default_email_port = "465" if _email_use_ssl else "587"
    try:
        _email_port = int(os.environ.get("DJANGO_EMAIL_PORT", _default_email_port).strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_PORT must be an integer between 1 and 65535."
        ) from exc
    if not (1 <= _email_port <= 65535):
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_PORT must be between 1 and 65535."
        )

    try:
        _email_timeout = float(os.environ.get("DJANGO_EMAIL_TIMEOUT", "10").strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_TIMEOUT must be a positive number."
        ) from exc
    if not math.isfinite(_email_timeout) or _email_timeout <= 0:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_TIMEOUT must be a positive number greater than 0."
        )
    if _email_timeout.is_integer():
        _email_timeout = int(_email_timeout)

    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": _email_host,
                "port": _email_port,
                "username": os.environ.get("DJANGO_EMAIL_USER", ""),
                "password": os.environ.get("DJANGO_EMAIL_PASSWORD", ""),
                "use_tls": _email_use_tls,
                "use_ssl": _email_use_ssl,
                "timeout": _email_timeout,
            },
        },
    }
else:
    DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "webmaster@localhost")
    SERVER_EMAIL = os.environ.get("DJANGO_SERVER_EMAIL", DEFAULT_FROM_EMAIL)
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.console.EmailBackend",
        },
    }


# ---------------------------------------------------------------------------
# Logging (security events and errors go to logs/security.log, git-ignored)
# ---------------------------------------------------------------------------
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "{asctime} {levelname} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "security.log",
            "maxBytes": 1_000_000,
            "backupCount": 5,
            "formatter": "standard",
            "encoding": "utf-8",
        },
    },
    "loggers": {
        "django.security": {
            "handlers": ["console", "security_file"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console", "security_file"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}