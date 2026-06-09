from rest_framework import serializers
from .models import Project, ProjectScope, ScopeStatusLog, ScopeDateChangeLog
from apps.accounts.serializers import UserListSerializer
from apps.clients.serializers import ClientSerializer
from apps.squads.serializers import SquadSerializer


class ScopeStatusLogSerializer(serializers.ModelSerializer):
    changed_by = UserListSerializer(read_only=True)
    old_status_display = serializers.CharField(source="get_old_status_display", read_only=True)
    new_status_display = serializers.CharField(source="get_new_status_display", read_only=True)

    class Meta:
        model = ScopeStatusLog
        fields = [
            "id", "scope", "changed_by", "old_status", "old_status_display",
            "new_status", "new_status_display", "reason", "timestamp",
        ]
        read_only_fields = ["id", "timestamp"]


class ScopeDateChangeLogSerializer(serializers.ModelSerializer):
    changed_by = UserListSerializer(read_only=True)

    class Meta:
        model = ScopeDateChangeLog
        fields = [
            "id", "scope", "changed_by", "field_changed",
            "old_value", "new_value", "reason", "delay_hours_added", "timestamp",
        ]
        read_only_fields = ["id", "timestamp"]


class ProjectScopeSerializer(serializers.ModelSerializer):
    assigned_squad = SquadSerializer(read_only=True)
    assigned_squad_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    assigned_member = UserListSerializer(read_only=True)
    assigned_member_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    project_type_display = serializers.CharField(source="get_project_type_display", read_only=True)
    project_size_display = serializers.CharField(source="get_project_size_display", read_only=True)
    testing_kind_display = serializers.CharField(source="get_testing_kind_display", read_only=True)
    access_type_display = serializers.CharField(source="get_access_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    status_logs = ScopeStatusLogSerializer(many=True, read_only=True)
    date_change_logs = ScopeDateChangeLogSerializer(many=True, read_only=True)

    class Meta:
        model = ProjectScope
        fields = [
            "id", "project", "name", "url", "file", "metadata",
            "assigned_squad", "assigned_squad_id",
            "assigned_member", "assigned_member_id",
            "start_date", "end_date", "actual_end_date", "status", "status_display",
            "delayed_hours", "pause_reason", "paused_at", "notes",
            "project_type", "project_type_display",
            "project_size", "project_size_display",
            "testing_kind", "testing_kind_display",
            "access_type", "access_type_display",
            "status_logs", "date_change_logs",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "status_logs", "date_change_logs"]

    def create(self, validated_data):
        print(f"[BACKEND-SERIALIZER] create() called with validated_data keys: {list(validated_data.keys())}")
        assigned_squad_id = validated_data.pop("assigned_squad_id", None)
        assigned_member_id = validated_data.pop("assigned_member_id", None)
        print(f"[BACKEND-SERIALIZER] assigned_squad_id={assigned_squad_id}, assigned_member_id={assigned_member_id}")

        try:
            instance = ProjectScope.objects.create(**validated_data)
            print(f"[BACKEND-SERIALIZER] ProjectScope created: id={instance.id}, name={instance.name}")
        except Exception as e:
            print(f"[BACKEND-SERIALIZER] FAILED to create ProjectScope: {type(e).__name__}: {e}")
            raise

        if assigned_squad_id is not None:
            from apps.squads.models import Squad
            instance.assigned_squad = Squad.objects.filter(id=assigned_squad_id).first() if assigned_squad_id else None
        if assigned_member_id is not None:
            from apps.accounts.models import User
            instance.assigned_member = User.objects.filter(id=assigned_member_id).first() if assigned_member_id else None

        if assigned_squad_id is not None or assigned_member_id is not None:
            instance.save()
        return instance

    def update(self, instance, validated_data):
        validated_data.pop("project", None)
        assigned_squad_id = validated_data.pop("assigned_squad_id", None)
        assigned_member_id = validated_data.pop("assigned_member_id", None)

        if assigned_squad_id is not None:
            from apps.squads.models import Squad
            instance.assigned_squad = Squad.objects.filter(id=assigned_squad_id).first() if assigned_squad_id else None
        if assigned_member_id is not None:
            from apps.accounts.models import User
            instance.assigned_member = User.objects.filter(id=assigned_member_id).first() if assigned_member_id else None

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class ProjectListSerializer(serializers.ModelSerializer):
    client = ClientSerializer(read_only=True)
    assigned_pm = UserListSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    scope_count = serializers.IntegerField(source="scopes.count", read_only=True)

    class Meta:
        model = Project
        fields = [
            "id", "client", "name", "assigned_pm",
            "status", "status_display",
            "start_date", "end_date", "actual_end_date",
            "scope_count", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ProjectDetailSerializer(serializers.ModelSerializer):
    client = ClientSerializer(read_only=True)
    client_id = serializers.UUIDField(write_only=True)
    assigned_pm = UserListSerializer(read_only=True)
    assigned_pm_id = serializers.UUIDField(write_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    scopes = ProjectScopeSerializer(many=True, read_only=True)

    class Meta:
        model = Project
        fields = [
            "id", "client", "client_id", "name",
            "assigned_pm", "assigned_pm_id",
            "status", "status_display",
            "start_date", "end_date", "actual_end_date",
            "scopes", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
