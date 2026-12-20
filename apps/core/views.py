from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from apps.contact.forms import ContactForm
from apps.projects.models import Project


def render_home(request, form=None, status=200):
    """Render the single-page portfolio (also used when the contact form has errors)."""
    context = {
        "projects": Project.objects.filter(is_published=True),
        "contact_form": form if form is not None else ContactForm(),
    }
    return render(request, "index.html", context, status=status)


@require_safe  # only GET and HEAD are allowed; POST etc. get a 405 response
def home(request):
    return render_home(request)


@require_safe
def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap"))
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /contact/",
        "",
        f"Sitemap: {sitemap_url}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")