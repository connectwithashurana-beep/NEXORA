from django.contrib import admin

from .models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "status", "currency", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "slug", "email")
    readonly_fields = ("slug", "created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False
