import re

from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class HomePageTests(TestCase):
    def test_home_page_loads(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "index.html")
        self.assertContains(response, "Nexora Technologies")

    def test_home_page_rejects_post(self):
        response = self.client.post(reverse("core:home"))
        self.assertEqual(response.status_code, 405)

    def test_security_headers_present(self):
        response = self.client.get(reverse("core:home"))
        csp = response.headers.get("Content-Security-Policy", "")
        self.assertIn("default-src 'self'", csp)
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("Referrer-Policy"), "same-origin")


class DesignSystemTests(TestCase):
    def test_inline_script_uses_matching_csp_nonce(self):
        response = self.client.get(reverse("core:home"))
        csp = response.headers["Content-Security-Policy"]
        match = re.search(r"script-src[^;]*'nonce-([^']+)'", csp)
        self.assertIsNotNone(match, "CSP header has no script nonce")
        self.assertContains(response, f'nonce="{match.group(1)}"')

    def test_no_inline_styles_or_handlers(self):
        html = self.client.get(reverse("core:home")).content.decode()
        self.assertNotIn(' style="', html)
        self.assertIsNone(re.search(r"\son[a-z]+=\"", html), "inline event handler found")

    def test_theme_toggle_and_skip_link_present(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "data-theme-toggle")
        self.assertContains(response, 'href="#main"')

    def test_static_assets_exist(self):
        for path in (
            "css/tokens.css", "css/base.css", "css/components.css",
            "js/main.js", "js/theme.js", "js/nav.js", "js/loader.js",
        ):
            self.assertIsNotNone(finders.find(path), f"missing static file: {path}")