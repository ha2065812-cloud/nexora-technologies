from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


def section(html, start_id, end_id=None):
    """Return the HTML of one section so counts don't leak between sections."""
    part = html.split(f'id="{start_id}"')[1]
    return part.split(f'id="{end_id}"')[0] if end_id else part


class JourneyTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("core:home"))
        self.html = self.response.content.decode()

    def test_education_shows_bscs_without_university_name(self):
        education = section(self.html, "education", "experience")
        self.assertIn("BS Computer Science (BSCS)", education)
        self.assertNotIn("University", education)
        self.assertNotIn("College", education)

    def test_experience_is_marked_placeholder(self):
        experience = section(self.html, "experience", "testimonials")
        self.assertEqual(experience.count("tag-placeholder"), 1)

    def test_testimonials_are_placeholder_with_no_fake_quotes(self):
        testimonials = section(self.html, "testimonials")
        self.assertEqual(testimonials.count("tag-placeholder"), 1)
        self.assertNotIn("<blockquote", testimonials)

    def test_nav_targets_exist(self):
        for anchor in ("education", "experience", "testimonials"):
            self.assertContains(self.response, f'id="{anchor}"')
            self.assertContains(self.response, f"#{anchor}")

    def test_journey_css_exists(self):
        self.assertIsNotNone(finders.find("css/journey.css"))