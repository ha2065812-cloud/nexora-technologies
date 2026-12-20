from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class ServicesTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("core:home"))

    def test_services_section_present(self):
        self.assertContains(self.response, 'id="services"')

    def test_four_service_cards(self):
        self.assertContains(self.response, 'class="card service-card"', count=4)

    def test_placeholders_are_marked(self):
        html = self.response.content.decode()
        # Only look inside the Services section (it ends where Projects begins).
        services_html = html.split('id="services"')[1].split('id="projects"')[0]
        self.assertEqual(services_html.count("tag-placeholder"), 4)

    def test_no_invented_prices(self):
        self.assertNotContains(self.response, "per hour")
        self.assertNotContains(self.response, "Starting at")

    def test_services_css_exists(self):
        self.assertIsNotNone(finders.find("css/services.css"))