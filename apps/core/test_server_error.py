from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.urls import path


def boom(request):
    raise RuntimeError("boom-secret-detail")


# Used only while these tests run (see ROOT_URLCONF below).
urlpatterns = [path("boom/", boom)]


@override_settings(DEBUG=False, ROOT_URLCONF="apps.core.test_server_error")
class ServerErrorPageTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        # assertLogs also keeps the expected crash out of logs/security.log.
        with self.assertLogs("django.request", level="ERROR"):
            self.response = self.client.get("/boom/")

    def test_returns_500_with_safe_page(self):
        self.assertEqual(self.response.status_code, 500)
        self.assertContains(self.response, "Something went wrong", status_code=500)
        self.assertContains(self.response, "Back to home", status_code=500)

    def test_no_internal_information_leaked(self):
        for leak in ("Traceback", "RuntimeError", "boom-secret-detail", "apps/core"):
            self.assertNotContains(self.response, leak, status_code=500)

    def test_is_not_indexed(self):
        self.assertContains(self.response, 'name="robots" content="noindex"', status_code=500)

    def test_template_is_standalone_and_csp_safe(self):
        source = (Path(settings.BASE_DIR) / "templates" / "500.html").read_text(encoding="utf-8")
        for forbidden in ("{%", "{{", "<script", "style=", "extends"):
            self.assertNotIn(forbidden, source)

    def test_security_headers_present(self):
        self.assertIn("default-src 'self'", self.response.headers["Content-Security-Policy"])
        self.assertEqual(self.response.headers["X-Frame-Options"], "DENY")

    def test_linked_stylesheets_exist(self):
        for css in ("css/tokens.css", "css/base.css", "css/errors.css", "img/favicon.svg"):
            self.assertIsNotNone(finders.find(css), css)