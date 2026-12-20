from django.core.validators import URLValidator
from django.db import models

# Only normal web links are allowed (blocks javascript:, ftp:, data: and similar).
web_url_validator = URLValidator(schemes=["http", "https"])


class Project(models.Model):
    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    summary = models.TextField(max_length=600)
    technologies = models.CharField(
        max_length=250,
        blank=True,
        help_text="Comma-separated, for example: Python, Django, CSS",
    )
    live_url = models.URLField(blank=True, validators=[web_url_validator])
    github_url = models.URLField(blank=True, validators=[web_url_validator])
    is_published = models.BooleanField(default=True)
    is_placeholder = models.BooleanField(
        default=False,
        help_text="Tick while the project is only a placeholder.",
    )
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title

    @property
    def tech_list(self):
        return [item.strip() for item in self.technologies.split(",") if item.strip()]