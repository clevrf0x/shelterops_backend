from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "job_position",
            "profile_photo",
            "location",
            "is_active",
            "date_joined",
        ]
        read_only_fields = ["id", "date_joined"]

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.profile_photo:
            request = self.context.get("request")
            url = instance.profile_photo.url
            ret["profile_photo"] = request.build_absolute_uri(url) if request else url
        else:
            ret["profile_photo"] = None
        return ret


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "password",
            "first_name",
            "last_name",
            "role",
            "job_position",
            "profile_photo",
            "location",
            "is_active",
        ]
        read_only_fields = ["id"]

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class ProfileUpdateSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "job_position",
            "profile_photo",
            "location",
            "is_active",
            "date_joined",
        ]
        read_only_fields = ["id", "email", "role", "date_joined"]

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.profile_photo:
            request = self.context.get("request")
            url = instance.profile_photo.url
            ret["profile_photo"] = request.build_absolute_uri(url) if request else url
        else:
            ret["profile_photo"] = None
        return ret


class UserListSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "job_position",
            "profile_photo",
            "location",
            "is_active",
        ]

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.profile_photo:
            request = self.context.get("request")
            url = instance.profile_photo.url
            ret["profile_photo"] = request.build_absolute_uri(url) if request else url
        else:
            ret["profile_photo"] = None
        return ret
