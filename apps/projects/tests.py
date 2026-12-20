from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Project


def make_project(**kwargs):
    data = {"title": "Test", "slug": "test", "summary": "A summary."}
    data.update(kwargs)
    return Project(**data)


class ProjectModelTests(TestCase):
    def test_rejects_javascript_url(self):
        with self.assertRaises(ValidationError):
            make_project(live_url="javascript:alert(1)").full_clean()

    def test_rejects_ftp_url(self):
        with self.assertRaises(ValidationError):
            make_project(github_url="ftp://example.com/file").full_clean()

    def test_accepts_https_url(self):
        make_project(live_url="https://example.com").full_clean()

    def test_tech_list_splits_and_trims(self):
        project = make_project(technologies="Python,  Django ,, CSS")
        self.assertEqual(project.tech_list, ["Python", "Django", "CSS"])


class ProjectsSectionTests(TestCase):
    def setUp(self):
        self.url = reverse("core:home")

    def test_seeded_placeholders_visible(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'id="projects"')
        self.assertContains(response, 'class="card project-card"', count=4)
        self.assertContains(response, "Birthday Surprise Website")

    def test_unpublished_project_is_hidden(self):
        Project.objects.create(title="Secret Draft", slug="secret", summary="x", is_published=False)
        self.assertNotContains(self.client.get(self.url), "Secret Draft")

    def test_title_is_escaped(self):
        Project.objects.create(
            title="<script>alert(1)</script>", slug="xss", summary="x"
        )
        response = self.client.get(self.url)
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_external_links_are_safe(self):
        Project.objects.create(
            title="Linked", slug="linked", summary="x",
            live_url="https://example.com", github_url="https://github.com/example/repo",
        )
        response = self.client.get(self.url)
        self.assertContains(response, 'href="https://example.com"')
        self.assertContains(response, 'rel="noopener noreferrer"', count=2)