from datetime import timedelta, timezone as dt_timezone
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.core.cache.backends.base import InvalidCacheBackendError
from django.core.cache.backends.db import DatabaseCache
from django.core.management import call_command
from django.db import OperationalError, ProgrammingError, connection, models
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import ContactMessage
from .views import RATE_LIMIT_MAX, _is_rate_limited

VALID = {
    "name": "Ali Khan",
    "email": "ali@example.com",
    "subject": "Website project",
    "message": "Hello, I would like a website for my shop.",
    "website": "",
}


class ContactSubmitTests(TestCase):
    def setUp(self):
        cache.clear()  # rate-limit counters must not leak between tests
        self.url = reverse("contact:submit")

    def test_get_redirects_to_contact_section(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, "/#contact", fetch_redirect_response=False)

    def test_valid_message_is_saved(self):
        response = self.client.post(self.url, VALID, follow=True)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertContains(response, "Your message has been sent")
        saved = ContactMessage.objects.get()
        self.assertEqual(saved.email, "ali@example.com")
        self.assertFalse(saved.is_read)

    def test_raw_ip_is_never_stored(self):
        self.client.post(self.url, VALID)
        saved = ContactMessage.objects.get()
        self.assertNotEqual(saved.ip_hash, "127.0.0.1")
        self.assertEqual(len(saved.ip_hash), 64)

    def test_csrf_token_is_required(self):
        strict_client = Client(enforce_csrf_checks=True)
        response = strict_client.post(self.url, VALID)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_honeypot_blocks_bots_silently(self):
        response = self.client.post(self.url, {**VALID, "website": "http://spam.example"})
        self.assertEqual(response.status_code, 302)  # bot sees "success"
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_invalid_email_rejected(self):
        response = self.client.post(self.url, {**VALID, "email": "not-an-email"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_short_message_rejected(self):
        response = self.client.post(self.url, {**VALID, "message": "Hi"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_newline_in_name_rejected(self):
        response = self.client.post(self.url, {**VALID, "name": "Ali\nBcc: x@example.com"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_submitted_html_is_escaped_on_error_page(self):
        payload = '"><script>alert(1)</script>'
        response = self.client.post(self.url, {**VALID, "name": payload, "email": "bad"})
        self.assertEqual(response.status_code, 400)
        # status_code=400 because the error page is returned with HTTP 400.
        self.assertNotContains(response, "<script>alert(1)</script>", status_code=400)
        # The input is shown back, but escaped, so it cannot run as code.
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;", status_code=400)

    def test_rate_limit_returns_429(self):
        for _ in range(RATE_LIMIT_MAX):
            self.client.post(self.url, VALID)
        response = self.client.post(self.url, VALID)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), RATE_LIMIT_MAX)


class ContactSectionTests(TestCase):
    def test_contact_section_has_form_with_csrf_and_honeypot(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'id="contact"')
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertContains(response, 'name="website"')
        self.assertContains(response, 'autocomplete="email"')


class ContactAdminTests(TestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_superuser(
            "tester", "tester@example.com", "a-very-long-test-password-123"
        )
        self.client.force_login(self.admin_user)

    def test_admin_cannot_add_messages_by_hand(self):
        response = self.client.get(reverse("admin:contact_contactmessage_add"))
        self.assertEqual(response.status_code, 403)

    def test_mark_read_action(self):
        msg = ContactMessage.objects.create(
            name="A", email="a@example.com", subject="Hello", message="A message body."
        )
        self.client.post(
            reverse("admin:contact_contactmessage_changelist"),
            {"action": "mark_read", "_selected_action": [msg.pk]},
        )
        msg.refresh_from_db()
        self.assertTrue(msg.is_read)


CACHE_TABLE = "nexora_cache_table"

DB_CACHE_SETTINGS = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": CACHE_TABLE,
        "TIMEOUT": 3600,
        "OPTIONS": {
            "MAX_ENTRIES": 10000,
            "CULL_FREQUENCY": 3,
        },
    }
}


def _cache_rows():
    """Raw (cache_key, expires) rows, read from the TEST database only."""
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT cache_key, expires FROM {CACHE_TABLE} ORDER BY cache_key")
        return cursor.fetchall()


def _seconds_until(raw_expires):
    expression = models.Expression(output_field=models.DateTimeField())
    converters = (
        connection.ops.get_db_converters(expression)
        + expression.get_db_converters(connection)
    )
    value = raw_expires
    for converter in converters:
        value = converter(value, expression, connection)
    if timezone.is_naive(value):
        value = timezone.make_aware(value, dt_timezone.utc)
    return (value - timezone.now()).total_seconds()


def _expire_rows(where_sql=""):
    expired_at = (
        timezone.now().astimezone(dt_timezone.utc) - timedelta(seconds=10)
    ).replace(microsecond=0)
    if not settings.USE_TZ:
        expired_at = expired_at.replace(tzinfo=None)
    with connection.cursor() as cursor:
        cursor.execute(
            f"UPDATE {CACHE_TABLE} SET expires = %s {where_sql}",
            [connection.ops.adapt_datetimefield_value(expired_at)],
        )


@override_settings(CACHES=DB_CACHE_SETTINGS)
class DatabaseCacheRateLimitTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # Safety guard first: refuse to run if the real development database is active.
        real_db = str((Path(settings.BASE_DIR) / "db.sqlite3").resolve())
        active_db = str(connection.settings_dict.get("NAME", ""))
        if active_db == real_db:
            raise RuntimeError("Refusing to create a cache table in the real db.sqlite3.")
        super().setUpClass()
        # Created inside the class transaction, so it is rolled back automatically.
        call_command("createcachetable", CACHE_TABLE, verbosity=0)

    def setUp(self):
        cache.clear()
        self.url = reverse("contact:submit")
        self.worker_one = caches.create_connection("default")
        self.worker_two = caches.create_connection("default")

    def _use(self, worker):
        return mock.patch("apps.contact.views.cache", worker)

    def test_database_cache_enforces_rate_limit_on_contact_view(self):
        for _ in range(RATE_LIMIT_MAX):
            self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        self.assertEqual(self.client.post(self.url, VALID).status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), RATE_LIMIT_MAX)

    def test_slots_are_shared_between_separate_cache_instances(self):
        self.assertIsNot(self.worker_one, self.worker_two)
        self.assertIsInstance(self.worker_one, DatabaseCache)
        self.assertIsInstance(self.worker_two, DatabaseCache)
        workers = [self.worker_one, self.worker_two]
        visitor = "a" * 64
        for attempt in range(RATE_LIMIT_MAX):
            with self._use(workers[attempt % 2]):
                self.assertFalse(_is_rate_limited(visitor))
        for worker in workers:
            with self._use(worker):
                self.assertTrue(_is_rate_limited(visitor))
        with self._use(self.worker_one):
            self.assertFalse(_is_rate_limited("b" * 64))  # other visitors unaffected

    def test_contact_view_shares_limit_across_separate_cache_instances(self):
        workers = [self.worker_one, self.worker_two]
        for attempt in range(RATE_LIMIT_MAX):
            with self._use(workers[attempt % 2]):
                self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        for worker in workers:
            with self._use(worker):
                self.assertEqual(self.client.post(self.url, VALID).status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), RATE_LIMIT_MAX)

    def test_one_key_per_allowed_attempt_and_one_hour_expiry(self):
        for _ in range(RATE_LIMIT_MAX):
            self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        rows = _cache_rows()
        self.assertEqual(len(rows), RATE_LIMIT_MAX)
        for _key, expires in rows:
            remaining = _seconds_until(expires)
            self.assertGreater(remaining, 3500)
            self.assertLessEqual(remaining, 3605)

    def test_blocked_attempts_do_not_extend_or_add_anything(self):
        for _ in range(RATE_LIMIT_MAX):
            self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        before = _cache_rows()
        for _ in range(3):
            self.assertEqual(self.client.post(self.url, VALID).status_code, 429)
        self.assertEqual(_cache_rows(), before)

    def test_single_expired_slot_frees_exactly_one_attempt(self):
        for _ in range(RATE_LIMIT_MAX):
            self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        self.assertEqual(self.client.post(self.url, VALID).status_code, 429)
        _expire_rows(f"WHERE cache_key = (SELECT MIN(cache_key) FROM {CACHE_TABLE})")
        self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        self.assertEqual(self.client.post(self.url, VALID).status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), RATE_LIMIT_MAX + 1)

    def test_database_cache_resets_after_all_slots_expire(self):
        for _ in range(RATE_LIMIT_MAX):
            self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        self.assertEqual(self.client.post(self.url, VALID).status_code, 429)
        _expire_rows()
        self.assertEqual(self.client.post(self.url, VALID).status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), RATE_LIMIT_MAX + 1)

    def test_silent_add_failure_with_table_present_returns_503(self):
        # add() returns False although no slot was stored (e.g. a swallowed DB error).
        with mock.patch.object(DatabaseCache, "add", return_value=False):
            with self.assertLogs("django.security.contact", level="ERROR"):
                response = self.client.post(self.url, VALID)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(ContactMessage.objects.count(), 0)


@override_settings(CACHES=DB_CACHE_SETTINGS)
class DatabaseCacheMissingTableTests(TestCase):
    """Real missing-table case: the test DB has no cache table, as in a fresh deployment."""

    def setUp(self):
        # Make the premise explicit (inside the test transaction, rolled back afterwards).
        with connection.cursor() as cursor:
            cursor.execute(f"DROP TABLE IF EXISTS {CACHE_TABLE}")
        self.assertNotIn(CACHE_TABLE, connection.introspection.table_names())
        self.url = reverse("contact:submit")

    def _assert_fail_closed(self, response, logs):
        self.assertEqual(response.status_code, 503)  # never 429
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(response, "temporarily unavailable", status_code=503)
        for leak in ("Traceback", "OperationalError", "no such table", CACHE_TABLE):
            self.assertNotContains(response, leak, status_code=503)
        self.assertNotIn(CACHE_TABLE, "\n".join(logs.output))

    def test_missing_cache_table_returns_503_without_details(self):
        with self.assertLogs("django.security.contact", level="ERROR") as logs:
            response = self.client.post(self.url, VALID)
        self._assert_fail_closed(response, logs)

    def test_missing_cache_table_with_silent_add_returns_503_not_429(self):
        # Reproduces a DatabaseCache.add() that returns False instead of raising.
        with mock.patch.object(DatabaseCache, "add", return_value=False):
            with self.assertLogs("django.security.contact", level="ERROR") as logs:
                response = self.client.post(self.url, VALID)
        self._assert_fail_closed(response, logs)


class RateLimitFailClosedTests(TestCase):
    """If the counter cannot be used the form pauses (503); other bugs still surface."""

    def setUp(self):
        cache.clear()
        self.url = reverse("contact:submit")

    def test_cache_failures_return_503_and_log_only_the_class_name(self):
        failures = (
            OperationalError("no such table: nexora_cache_table"),
            ProgrammingError("relation does not exist"),
            InvalidCacheBackendError("bad backend"),
        )
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                with mock.patch("apps.contact.views.cache") as fake_cache:
                    fake_cache.add.side_effect = failure
                    with self.assertLogs("django.security.contact", level="ERROR") as logs:
                        response = self.client.post(self.url, VALID)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(ContactMessage.objects.count(), 0)
                self.assertContains(response, "temporarily unavailable", status_code=503)
                for leak in ("Traceback", "no such table", CACHE_TABLE):
                    self.assertNotContains(response, leak, status_code=503)
                logged = "\n".join(logs.output)
                self.assertIn(type(failure).__name__, logged)
                self.assertNotIn(CACHE_TABLE, logged)

    def test_unrelated_errors_are_not_hidden(self):
        with mock.patch("apps.contact.views.cache") as fake_cache:
            fake_cache.add.side_effect = RuntimeError("real bug")
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, VALID)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_add_false_without_readback_returns_503(self):
        with mock.patch("apps.contact.views.cache") as fake_cache:
            fake_cache.add.return_value = False
            fake_cache.get_many.return_value = {}
            with self.assertLogs("django.security.contact", level="ERROR"):
                response = self.client.post(self.url, VALID)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_partial_readback_returns_503(self):
        with mock.patch("apps.contact.views.cache") as fake_cache:
            fake_cache.add.return_value = False
            fake_cache.get_many.side_effect = lambda keys: {k: 1 for k in keys[:-1]}
            with self.assertLogs("django.security.contact", level="ERROR"):
                response = self.client.post(self.url, VALID)
        self.assertEqual(response.status_code, 503)

    def test_readback_error_returns_503_and_logs_only_the_class_name(self):
        with mock.patch("apps.contact.views.cache") as fake_cache:
            fake_cache.add.return_value = False
            fake_cache.get_many.side_effect = OperationalError(
                "no such table: nexora_cache_table"
            )
            with self.assertLogs("django.security.contact", level="ERROR") as logs:
                response = self.client.post(self.url, VALID)
        self.assertEqual(response.status_code, 503)
        logged = "\n".join(logs.output)
        self.assertIn("OperationalError", logged)
        self.assertNotIn(CACHE_TABLE, logged)

    def test_all_slots_confirmed_returns_429_not_503(self):
        with mock.patch("apps.contact.views.cache") as fake_cache:
            fake_cache.add.return_value = False
            fake_cache.get_many.side_effect = lambda keys: {k: 1 for k in keys}
            response = self.client.post(self.url, VALID)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), 0)