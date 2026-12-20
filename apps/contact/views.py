import hashlib
import hmac
import logging

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.cache.backends.base import InvalidCacheBackendError
from django.db import DatabaseError
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect

from apps.core.views import render_home

from .forms import ContactForm

# A child of "django.security", so these warnings reach logs/security.log.
logger = logging.getLogger("django.security.contact")

RATE_LIMIT_MAX = 8        # attempts allowed...
RATE_LIMIT_WINDOW = 3600  # ...per this many seconds, per visitor


class RateLimitUnavailable(Exception):
    """The shared rate-limit cache could not be used (missing table, database or cache error)."""


# Only cache/database failures are handled here. Any other exception is a real
# bug and must still surface instead of being hidden.
CACHE_FAILURES = (DatabaseError, InvalidCacheBackendError)


def _hash_ip(request):
    ip = request.META.get("REMOTE_ADDR", "")
    return hmac.new(settings.SECRET_KEY.encode(), ip.encode(), hashlib.sha256).hexdigest()


def _is_rate_limited(ip_hash):
    """Sliding window using one cache key ("slot") per allowed attempt.

    Each allowed attempt holds one of RATE_LIMIT_MAX slots for RATE_LIMIT_WINDOW
    seconds. cache.add() only succeeds for a free (or expired) slot, so the count
    stays correct across workers, and blocked attempts write nothing, so they
    never extend anyone's lockout.

    add() returning True is trustworthy (the slot was stored). add() returning
    False is NOT proof of a full window: DatabaseCache.add() also returns False
    for some database errors. So "limited" is only reported when all slots can be
    read back. Anything else raises RateLimitUnavailable (the caller fails closed).
    """
    keys = [f"contact-rl:{ip_hash}:{slot}" for slot in range(1, RATE_LIMIT_MAX + 1)]
    try:
        for key in keys:
            if cache.add(key, 1, RATE_LIMIT_WINDOW):
                return False
        if len(cache.get_many(keys)) == RATE_LIMIT_MAX:
            return True
    except CACHE_FAILURES as exc:
        # Log the exception class only: its message can contain table or SQL details.
        logger.error(
            "Contact form rate-limit cache unavailable (%s). "
            "In production run `python manage.py createcachetable`.",
            type(exc).__name__,
        )
        raise RateLimitUnavailable from exc
    logger.error(
        "Contact form rate-limit slots could not be confirmed; failing closed. "
        "In production run `python manage.py createcachetable`."
    )
    raise RateLimitUnavailable


def _home_contact_url():
    return f"{reverse('core:home')}#contact"


@csrf_protect
def submit(request):
    if request.method != "POST":
        return redirect(_home_contact_url())

    ip_hash = _hash_ip(request)

    try:
        rate_limited = _is_rate_limited(ip_hash)
    except RateLimitUnavailable:
        # Fail closed: without a working counter the form pauses, never unlimited.
        messages.error(
            request,
            "The contact form is temporarily unavailable. Please try again later.",
        )
        return render_home(request, form=ContactForm(request.POST), status=503)

    if rate_limited:
        logger.warning("Contact form rate limit hit (visitor %s)", ip_hash[:12])
        messages.error(request, "Too many attempts. Please try again later.")
        return render_home(request, form=ContactForm(request.POST), status=429)

    # Honeypot: real visitors never see or fill this field.
    if request.POST.get("website"):
        logger.warning("Contact form honeypot triggered (visitor %s)", ip_hash[:12])
        messages.success(request, "Thank you! Your message has been sent.")
        return redirect(_home_contact_url())

    form = ContactForm(request.POST)
    if not form.is_valid():
        return render_home(request, form=form, status=400)

    contact_message = form.save(commit=False)
    contact_message.ip_hash = ip_hash
    contact_message.save()

    messages.success(request, "Thank you! Your message has been sent.")
    return redirect(_home_contact_url())