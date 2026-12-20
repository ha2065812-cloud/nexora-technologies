import re

from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class FaviconTests(TestCase):
    def test_favicon_file_exists(self):
        self.assertIsNotNone(finders.find("img/favicon.svg"))

    def test_home_page_links_the_favicon(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'rel="icon"')
        self.assertContains(response, "img/favicon.svg")

    def test_favicon_ico_redirects_to_svg(self):
        response = self.client.get("/favicon.ico")
        self.assertRedirects(
            response, "/static/img/favicon.svg", fetch_redirect_response=False
        )


class MetaTagTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("core:home"))
        self.html = self.response.content.decode()

    def test_title_and_description_present(self):
        self.assertContains(self.response, "<title>Nexora Technologies | Hashim Abdullah</title>")
        match = re.search(r'<meta name="description" content="([^"]+)"', self.html)
        self.assertIsNotNone(match)
        self.assertLessEqual(len(match.group(1)), 160)

    def test_canonical_url_matches_request(self):
        self.assertContains(self.response, '<link rel="canonical" href="http://testserver/">')

    def test_open_graph_tags_present(self):
        for tag in (
            'property="og:type"',
            'property="og:site_name"',
            'property="og:url" content="http://testserver/"',
            'property="og:title"',
            'property="og:description"',
        ):
            self.assertContains(self.response, tag)

    def test_twitter_card_present(self):
        self.assertContains(self.response, 'name="twitter:card" content="summary"')

    def test_no_og_image_pointing_at_missing_file(self):
        self.assertNotContains(self.response, "og:image")

    def test_canonical_ignores_query_string_injection(self):
        response = self.client.get(reverse("core:home") + '?x="><script>alert(1)</script>')
        self.assertNotContains(response, "<script>alert(1)</script>")