from rest_framework import serializers
from .models import Squad, SquadMembership, Holiday
from apps.accounts.serializers import UserListSerializer


class SquadMembershipSerializer(serializers.ModelSerializer):
    user = UserListSerializer(read_only=True)
    user_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = SquadMembership
        fields = ["id", "user", "user_id", "is_lead", "joined_at"]
        read_only_fields = ["id", "joined_at"]


class SquadSerializer(serializers.ModelSerializer):
    members = UserListSerializer(many=True, read_only=True)
    member_count = serializers.IntegerField(source="members.count", read_only=True)
    country_display = serializers.CharField(source="get_country_display", read_only=True)

    class Meta:
        model = Squad
        fields = [
            "id", "name", "description", "country", "country_display",
            "members", "member_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SquadDetailSerializer(serializers.ModelSerializer):
    squad_memberships = SquadMembershipSerializer(many=True, read_only=True)
    member_count = serializers.IntegerField(source="members.count", read_only=True)
    country_display = serializers.CharField(source="get_country_display", read_only=True)

    class Meta:
        model = Squad
        fields = [
            "id", "name", "description", "country", "country_display",
            "squad_memberships", "member_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class HolidaySerializer(serializers.ModelSerializer):
    country_display = serializers.CharField(source="get_country_display", read_only=True)

    class Meta:
        model = Holiday
        fields = ["id", "name", "date", "country", "country_display", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]
