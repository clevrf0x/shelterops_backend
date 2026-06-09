import uuid
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.accounts.models import User
from apps.clients.models import Client
from apps.projects.models import Project, ProjectScope


class ActivityLog(models.Model):
    class TargetType(models.TextChoices):
        PROJECT = "PROJECT", "Project"
        SCOPE = "SCOPE", "Scope"
        SQUAD = "SQUAD", "Squad"
        USER = "USER", "User"
        CLIENT = "CLIENT", "Client"
        HOLIDAY = "HOLIDAY", "Holiday"

    class Action(models.TextChoices):
        CREATED = "CREATED", "Created"
        UPDATED = "UPDATED", "Updated"
        DELETED = "DELETED", "Deleted"
        STATUS_CHANGED = "STATUS_CHANGED", "Status Changed"
        ASSIGNED = "ASSIGNED", "Assigned"
        COMMENTED = "COMMENTED", "Commented"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="activities"
    )
    target_type = models.CharField(max_length=50, choices=TargetType.choices)
    target_id = models.UUIDField()
    action = models.CharField(max_length=50, choices=Action.choices)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    description = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    related_project = models.ForeignKey(
        Project, on_delete=models.SET_NULL, null=True, blank=True, db_index=True
    )
    related_scope = models.ForeignKey(
        ProjectScope, on_delete=models.SET_NULL, null=True, blank=True, db_index=True
    )
    related_client = models.ForeignKey(
        Client, on_delete=models.SET_NULL, null=True, blank=True, db_index=True
    )

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.actor} {self.action} {self.target_type} at {self.timestamp}"


def attachment_file_path(instance, filename):
    ext = filename.split(".")[-1] if "." in filename else "bin"
    return f"attachments/{instance.uploaded_by_id}/{instance.id}.{ext}"


class Attachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file = models.FileField(upload_to=attachment_file_path)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="attachments"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.original_name


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="comments"
    )
    content = models.TextField(blank=True)
    attachments = models.ManyToManyField(
        Attachment, blank=True, related_name="comments"
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.UUIDField()
    content_object = GenericForeignKey("content_type", "object_id")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Comment by {self.author.full_name}"


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        ASSIGNMENT = "ASSIGNMENT", "Assignment"
        STATUS_CHANGE = "STATUS_CHANGE", "Status Change"
        MENTION = "MENTION", "Mention"
        DEADLINE = "DEADLINE", "Deadline"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notifications"
    )
    notification_type = models.CharField(
        max_length=50, choices=NotificationType.choices
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    related_project = models.ForeignKey(
        Project, on_delete=models.CASCADE, blank=True, null=True
    )
    related_scope = models.ForeignKey(
        ProjectScope, on_delete=models.CASCADE, blank=True, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.notification_type} for {self.recipient.full_name}"
