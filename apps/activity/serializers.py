from rest_framework import serializers
from django.contrib.contenttypes.models import ContentType
from .models import ActivityLog, Attachment, Comment, Notification
from .utils import parse_mentions, log_activity
from apps.accounts.serializers import UserListSerializer


class ActivityLogSerializer(serializers.ModelSerializer):
    actor = UserListSerializer(read_only=True)
    action_display = serializers.CharField(source="get_action_display", read_only=True)
    target_type_display = serializers.CharField(source="get_target_type_display", read_only=True)

    class Meta:
        model = ActivityLog
        fields = [
            "id", "actor", "target_type", "target_type_display",
            "target_id", "action", "action_display",
            "old_value", "new_value", "description", "timestamp",
        ]
        read_only_fields = ["id", "timestamp"]


class AttachmentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    file = serializers.FileField(write_only=True)

    class Meta:
        model = Attachment
        fields = [
            "id", "file", "url", "original_name", "content_type", "size", "created_at",
        ]
        read_only_fields = ["id", "url", "original_name", "content_type", "size", "created_at"]

    def get_url(self, obj):
        request = self.context.get("request")
        url = obj.file.url
        if request:
            return request.build_absolute_uri(url)
        return url


class CommentSerializer(serializers.ModelSerializer):
    author = UserListSerializer(read_only=True)
    content_type_model = serializers.CharField(write_only=True)
    object_id = serializers.UUIDField(write_only=True)
    attachments = AttachmentSerializer(many=True, read_only=True)
    attachment_ids = serializers.ListField(
        child=serializers.UUIDField(),
        write_only=True,
        required=False,
        allow_empty=True,
    )

    class Meta:
        model = Comment
        fields = [
            "id", "author", "content", "attachments", "attachment_ids",
            "content_type_model", "object_id",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def create(self, validated_data):
        attachment_ids = validated_data.pop("attachment_ids", [])
        ct_model = validated_data.pop("content_type_model")
        obj_id = validated_data.pop("object_id")
        ct = ContentType.objects.get(model=ct_model.lower())
        comment = Comment.objects.create(
            content_type=ct,
            object_id=obj_id,
            **validated_data
        )
        if attachment_ids:
            comment.attachments.set(
                Attachment.objects.filter(id__in=attachment_ids)
            )

        # Parse mentions and create notifications + activity logs
        mentioned_users = parse_mentions(comment.content)
        target_type_str = ""
        target_name = ""
        if ct_model.lower() == "project":
            target_type_str = ActivityLog.TargetType.PROJECT
            from apps.projects.models import Project
            try:
                target_name = Project.objects.values_list("name", flat=True).get(id=obj_id)
            except Project.DoesNotExist:
                pass
        elif ct_model.lower() == "projectscope":
            target_type_str = ActivityLog.TargetType.SCOPE
            from apps.projects.models import ProjectScope
            try:
                target_name = ProjectScope.objects.values_list("name", flat=True).get(id=obj_id)
            except ProjectScope.DoesNotExist:
                pass

        for user in mentioned_users:
            if user.id == comment.author_id:
                continue
            notification_data = {
                "recipient": user,
                "notification_type": Notification.NotificationType.MENTION,
                "title": f"You were mentioned by {comment.author.full_name}",
                "message": comment.content[:200],
            }
            if ct_model.lower() == "project":
                from apps.projects.models import Project
                try:
                    notification_data["related_project"] = Project.objects.get(id=obj_id)
                except Project.DoesNotExist:
                    pass
            elif ct_model.lower() == "projectscope":
                from apps.projects.models import ProjectScope
                try:
                    scope = ProjectScope.objects.select_related("project").get(id=obj_id)
                    notification_data["related_scope"] = scope
                    notification_data["related_project"] = scope.project
                except ProjectScope.DoesNotExist:
                    pass
            Notification.objects.create(**notification_data)

            # Log mention activity
            related_project = None
            related_scope = None
            if ct_model.lower() == "project":
                from apps.projects.models import Project
                try:
                    related_project = Project.objects.get(id=obj_id)
                except Project.DoesNotExist:
                    pass
            elif ct_model.lower() == "projectscope":
                from apps.projects.models import ProjectScope
                try:
                    related_scope = ProjectScope.objects.select_related("project").get(id=obj_id)
                    related_project = related_scope.project
                except ProjectScope.DoesNotExist:
                    pass
            log_activity(
                actor=comment.author,
                target_type=target_type_str or ActivityLog.TargetType.PROJECT,
                target_id=obj_id,
                action=ActivityLog.Action.COMMENTED,
                new_value=user.email,
                description=f"Mentioned {user.full_name} ({user.email}) in a comment on '{target_name}'.",
                related_project=related_project,
                related_scope=related_scope,
            )

        return comment


class NotificationProjectSerializer(serializers.ModelSerializer):
    class Meta:
        from apps.projects.models import Project
        model = Project
        fields = ["id", "name"]


class NotificationScopeSerializer(serializers.ModelSerializer):
    class Meta:
        from apps.projects.models import ProjectScope
        model = ProjectScope
        fields = ["id", "name"]


class NotificationSerializer(serializers.ModelSerializer):
    notification_type_display = serializers.CharField(source="get_notification_type_display", read_only=True)
    related_project = NotificationProjectSerializer(read_only=True)
    related_scope = NotificationScopeSerializer(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "notification_type", "notification_type_display",
            "title", "message", "is_read",
            "related_project", "related_scope", "created_at",
        ]
        read_only_fields = ["id", "created_at"]
