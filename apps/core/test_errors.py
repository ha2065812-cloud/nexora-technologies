from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings


@override_settings(DEBUG=False)
class NotFoundPageTests(TestCase):
    def setUp(self):
        self.response = self.client.get("/this-page-does-not-exist/")

    def test_returns_404_with_branded_page(self):
        self.assertEqual(self.response.status_code, 404)
        self.assertContains(self.response, "Page not found", status_code=404)
        self.assertContains(self.response, "Back to home", status_code=404)

    def test_keeps_site_navigation(self):
        self.assertContains(self.response, 'id="nav-menu"', status_code=404)

    def test_no_internal_information_leaked(self):
        for leak in ("Traceback", "URLconf", "this-page-does-not-exist", "settings"):
            self.assertNotContains(self.response, leak, status_code=404)

    def test_is_not_indexed(self):
        self.assertContains(self.response, 'name="robots" content="noindex"', status_code=404)

    def test_no_canonical_or_og_url_on_error_page(self):
        self.assertNotContains(self.response, 'rel="canonical"', status_code=404)
        self.assertNotContains(self.response, 'property="og:url"', status_code=404)

    def test_security_headers_present(self):
        self.assertIn("default-src 'self'", self.response.headers["Content-Security-Policy"])
        self.assertEqual(self.response.headers["X-Frame-Options"], "DENY")

    def test_errors_css_exists(self):
        self.assertIsNotNone(finders.find("css/errors.css"))