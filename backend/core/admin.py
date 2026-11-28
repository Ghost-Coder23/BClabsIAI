from django.contrib import admin
from .models import Agent, AgentExecution, Department, Project, Task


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


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ("title", "status", "priority", "assigned_agent", "due_date")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "client_name", "status", "target_date", "created_by", "updated_at")
    list_filter = ("status",)
    search_fields = ("name", "client_name", "description")
    inlines = (TaskInline,)


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "status", "priority", "assigned_agent", "due_date")
    list_filter = ("status", "priority", "project")
    search_fields = ("title", "description", "project__name")


@admin.register(AgentExecution)
class AgentExecutionAdmin(admin.ModelAdmin):
    list_display = ("id", "agent", "task", "status", "attempts", "created_at", "finished_at")
    list_filter = ("status", "provider", "created_at")
    search_fields = ("agent__name", "task__title", "error_message")
    readonly_fields = ("created_at", "updated_at", "started_at", "finished_at", "output_text", "error_message")
