from rest_framework import serializers
from .models import Client
from apps.projects.models import Project


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = [
            "id",
            "name",
            "industry",
            "contact_email",
            "contact_phone",
            "address",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class NestedProjectSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    scope_count = serializers.IntegerField(source="scopes.count", read_only=True)

    class Meta:
        model = Project
        fields = [
            "id", "name", "status", "status_display",
            "start_date", "end_date", "actual_end_date",
            "scope_count", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ClientDetailSerializer(serializers.ModelSerializer):
    projects = NestedProjectSerializer(many=True, read_only=True)
    project_count = serializers.IntegerField(source="projects.count", read_only=True)

    class Meta:
        model = Client
        fields = [
            "id",
            "name",
            "industry",
            "contact_email",
            "contact_phone",
            "address",
            "projects",
            "project_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "projects", "project_count"]
