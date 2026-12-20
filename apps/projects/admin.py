from django.contrib import admin

from .models import Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "is_published", "is_placeholder", "order", "created_at")
    list_editable = ("is_published", "order")
    list_filter = ("is_published", "is_placeholder")
    search_fields = ("title", "summary", "technologies")
    prepopulated_fields = {"slug": ("title",)}