from rest_framework import generics, permissions, filters, parsers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from .models import ActivityLog, Attachment, Comment, Notification
from .serializers import (
    ActivityLogSerializer, AttachmentSerializer, CommentSerializer, NotificationSerializer
)
from .utils import log_activity, parse_mentions
from apps.projects.models import Project, ProjectScope
from apps.accounts.permissions import (
    IsAdminOrPentesterOrReadOnly,
    IsAdminOrPentesterOrPMOrReadOnly,
)


class ActivityLogListView(generics.ListAPIView):
    queryset = ActivityLog.objects.select_related("actor").all()
    serializer_class = ActivityLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["actor__first_name", "actor__last_name", "description", "target_type"]
    ordering_fields = ["timestamp"]

    def get_queryset(self):
        queryset = super().get_queryset()
        target_type = self.request.query_params.get("target_type")
        target_id = self.request.query_params.get("target_id")
        action = self.request.query_params.get("action")
        actor = self.request.query_params.get("actor")
        project = self.request.query_params.get("project")
        scope = self.request.query_params.get("scope")
        client = self.request.query_params.get("client")
        date_from = self.request.query_params.get("date_from")
        date_to = self.request.query_params.get("date_to")
        if target_type:
            queryset = queryset.filter(target_type=target_type)
        if target_id:
            queryset = queryset.filter(target_id=target_id)
        if action:
            queryset = queryset.filter(action=action)
        if actor:
            queryset = queryset.filter(actor_id=actor)
        if project:
            queryset = queryset.filter(related_project_id=project)
        if scope:
            queryset = queryset.filter(related_scope_id=scope)
        if client:
            queryset = queryset.filter(related_client_id=client)
        if date_from:
            queryset = queryset.filter(timestamp__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(timestamp__date__lte=date_to)
        return queryset


class AttachmentUploadView(generics.CreateAPIView):
    queryset = Attachment.objects.all()
    serializer_class = AttachmentSerializer
    permission_classes = [IsAdminOrPentesterOrPMOrReadOnly]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def perform_create(self, serializer):
        uploaded_file = self.request.FILES["file"]
        instance = serializer.save(
            uploaded_by=self.request.user,
            original_name=uploaded_file.name,
            content_type=uploaded_file.content_type or "",
            size=uploaded_file.size,
        )
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.PROJECT,
            target_id=instance.id,
            action=ActivityLog.Action.COMMENTED,
            new_value=instance.original_name,
            description=f"Uploaded file '{instance.original_name}' ({instance.size} bytes, {instance.content_type or 'unknown type'}).",
        )


class CommentListCreateView(generics.ListCreateAPIView):
    queryset = (
        Comment.objects
        .select_related("author")
        .prefetch_related("attachments")
        .all()
    )
    serializer_class = CommentSerializer
    permission_classes = [IsAdminOrPentesterOrPMOrReadOnly]
    parser_classes = [parsers.JSONParser]

    def get_queryset(self):
        queryset = super().get_queryset()
        content_type = self.request.query_params.get("content_type_model") or self.request.query_params.get("content_type")
        object_id = self.request.query_params.get("object_id")
        if content_type and object_id:
            ct = ContentType.objects.get(model=content_type.lower())
            queryset = queryset.filter(content_type=ct, object_id=object_id)
        return queryset

    def perform_create(self, serializer):
        comment = serializer.save(author=self.request.user)
        # Determine target info from the generic relation
        target = comment.content_object
        target_type_str = ""
        target_id = None
        target_name = ""
        related_project = None
        related_scope = None
        if target:
            target_id = target.id
            if isinstance(target, Project):
                target_type_str = ActivityLog.TargetType.PROJECT
                target_name = target.name
                related_project = target
            elif isinstance(target, ProjectScope):
                target_type_str = ActivityLog.TargetType.SCOPE
                target_name = target.name
                related_scope = target
                related_project = target.project

        attachment_count = comment.attachments.count()
        mention_count = len(parse_mentions(comment.content))

        desc_parts = [f"Commented on '{target_name}'"]
        if attachment_count:
            desc_parts.append(f"with {attachment_count} attachment(s)")
        if mention_count:
            desc_parts.append(f"and mentioned {mention_count} user(s)")

        log_activity(
            actor=self.request.user,
            target_type=target_type_str or ActivityLog.TargetType.PROJECT,
            target_id=target_id or comment.id,
            action=ActivityLog.Action.COMMENTED,
            new_value=comment.content[:200] if comment.content else "",
            description=" ".join(desc_parts) + ".",
            related_project=related_project,
            related_scope=related_scope,
        )


class CommentDetailView(generics.RetrieveDestroyAPIView):
    queryset = Comment.objects.select_related("author").prefetch_related("attachments").all()
    serializer_class = CommentSerializer
    permission_classes = [IsAdminOrPentesterOrPMOrReadOnly]

    def get_object(self):
        obj = super().get_object()
        if obj.author != self.request.user:
            self.permission_denied(self.request, message="You can only delete your own comments.")
        return obj

    def perform_destroy(self, instance):
        target = instance.content_object
        target_type_str = ""
        target_id = None
        target_name = ""
        related_project = None
        related_scope = None
        if target:
            target_id = target.id
            if isinstance(target, Project):
                target_type_str = ActivityLog.TargetType.PROJECT
                target_name = target.name
                related_project = target
            elif isinstance(target, ProjectScope):
                target_type_str = ActivityLog.TargetType.SCOPE
                target_name = target.name
                related_scope = target
                related_project = target.project
        log_activity(
            actor=self.request.user,
            target_type=target_type_str or ActivityLog.TargetType.PROJECT,
            target_id=target_id or instance.id,
            action=ActivityLog.Action.COMMENTED,
            old_value=instance.content[:200] if instance.content else "",
            description=f"Deleted a comment on '{target_name}'.",
            related_project=related_project,
            related_scope=related_scope,
        )
        super().perform_destroy(instance)


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            Notification.objects
            .filter(recipient=self.request.user)
            .select_related("related_project", "related_scope")
        )


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def unread_notification_count(request):
    count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return Response({"unread_count": count})


@api_view(["PATCH"])
@permission_classes([permissions.IsAuthenticated])
def mark_notification_read(request, pk):
    notification = Notification.objects.filter(pk=pk, recipient=request.user).first()
    if not notification:
        return Response({"detail": "Not found."}, status=404)
    notification.is_read = True
    notification.save()
    return Response(NotificationSerializer(notification).data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def mark_all_notifications_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return Response({"detail": "All notifications marked as read."})
