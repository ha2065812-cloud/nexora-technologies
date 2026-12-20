import re

from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class HeroTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("core:home"))

    def test_board_text_is_present(self):
        self.assertContains(self.response, "WELCOME!")
        self.assertContains(self.response, "HASHIM ABDULLAH")
        self.assertContains(self.response, "FULL-STACK WEB DEVELOPER")

    def test_presenter_stage_and_actions_present(self):
        self.assertContains(self.response, 'id="presenter"')
        self.assertContains(self.response, 'href="#contact"')

    def test_hero_has_single_h1(self):
        html = self.response.content.decode()
        self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)

    def test_hero_css_exists(self):
        self.assertIsNotNone(finders.find("css/hero.css"))