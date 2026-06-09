from django.contrib import admin
from .models import Project, ProjectScope


class ProjectScopeInline(admin.TabularInline):
    model = ProjectScope
    extra = 1


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["name", "client", "assigned_pm", "status", "start_date", "end_date"]
    list_filter = ["status", "client"]
    search_fields = ["name", "client__name"]
    inlines = [ProjectScopeInline]


@admin.register(ProjectScope)
class ProjectScopeAdmin(admin.ModelAdmin):
    list_display = ["name", "project", "assigned_squad", "status", "project_type", "project_size"]
    list_filter = ["status", "project_type", "project_size", "testing_kind", "access_type"]
    search_fields = ["name", "project__name"]
