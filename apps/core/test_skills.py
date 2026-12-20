from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

EXPECTED_SKILLS = [
    "HTML5",
    "CSS3",
    "JavaScript",
    "Bootstrap",
    "Responsive Web Design",
    "Frontend Development",
    "Python",
    "Django",
    "Backend Development",
    "Database Management",
    "Git and GitHub",
    "Web Application Security",
]


class SkillsTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("core:home"))

    def test_skills_section_present(self):
        self.assertContains(self.response, 'id="skills"')

    def test_all_twelve_skills_listed(self):
        for skill in EXPECTED_SKILLS:
            self.assertContains(self.response, f'<li class="chip">{skill}</li>', html=False)

    def test_no_invented_proficiency_ratings(self):
        self.assertNotContains(self.response, "<progress")
        self.assertNotContains(self.response, "proficiency")

    def test_skills_css_exists(self):
        self.assertIsNotNone(finders.find("css/skills.css"))