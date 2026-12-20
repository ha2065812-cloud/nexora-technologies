from django.db import migrations

PLACEHOLDERS = [
    ("nexora-technologies-website", "Nexora Technologies Website", "Details coming soon."),
    ("birthday-surprise-website", "Birthday Surprise Website", "Details coming soon."),
    ("login-and-signup-website", "Login and Signup Website", "Details coming soon."),
    ("future-projects", "Future Projects", "More projects will be added here."),
]


def add_placeholders(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    for order, (slug, title, summary) in enumerate(PLACEHOLDERS, start=1):
        Project.objects.get_or_create(
            slug=slug,
            defaults={
                "title": title,
                "summary": summary,
                "is_placeholder": True,
                "is_published": True,
                "order": order,
            },
        )


def remove_placeholders(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    Project.objects.filter(slug__in=[p[0] for p in PLACEHOLDERS], is_placeholder=True).delete()


class Migration(migrations.Migration):
    dependencies = [("projects", "0001_initial")]
    operations = [migrations.RunPython(add_placeholders, remove_placeholders)]