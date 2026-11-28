from django.contrib import admin
from .models import Agent, Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "sort_order", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "role", "status", "model_policy", "autonomy_level")
    list_filter = ("department", "status", "model_policy", "autonomy_level")
    search_fields = ("name", "role", "description")
    prepopulated_fields = {"slug": ("name",)}
