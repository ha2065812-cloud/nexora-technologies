import re

from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class AboutTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("core:home"))

    def test_about_section_present(self):
        self.assertContains(self.response, 'id="about"')
        self.assertContains(self.response, "Hashim Abdullah")

    def test_nav_about_link_has_a_target(self):
        self.assertContains(self.response, "#about")
        self.assertContains(self.response, 'id="about"')

    def test_draft_comment_not_sent_to_visitors(self):
        self.assertNotContains(self.response, "DRAFT BIO")

    def test_page_still_has_single_h1(self):
        html = self.response.content.decode()
        self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)

    def test_sections_css_exists(self):
        self.assertIsNotNone(finders.find("css/sections.css"))