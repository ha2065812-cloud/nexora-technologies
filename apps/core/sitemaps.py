from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticViewSitemap(Sitemap):
    """Public pages only. Admin and the contact POST endpoint are never listed."""

    def items(self):
        return ["core:home"]

    def location(self, item):
        return reverse(item)