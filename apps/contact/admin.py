from django.contrib import admin

from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("name", "email", "subject", "message")
    fields = ("name", "email", "subject", "message", "created_at", "ip_hash", "is_read")
    readonly_fields = ("name", "email", "subject", "message", "created_at", "ip_hash")
    actions = ["mark_read", "mark_unread"]

    def has_add_permission(self, request):
        # Messages only come from the public form, never typed in by hand.
        return False

    @admin.action(description="Mark selected messages as read")
    def mark_read(self, request, queryset):
        queryset.update(is_read=True)

    @admin.action(description="Mark selected messages as unread")
    def mark_unread(self, request, queryset):
        queryset.update(is_read=False)