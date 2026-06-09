from django.contrib import admin
from .models import Squad, SquadMembership


class SquadMembershipInline(admin.TabularInline):
    model = SquadMembership
    extra = 1


@admin.register(Squad)
class SquadAdmin(admin.ModelAdmin):
    list_display = ["name", "member_count", "created_at"]
    search_fields = ["name"]
    inlines = [SquadMembershipInline]
