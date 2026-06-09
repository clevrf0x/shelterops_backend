import uuid
from django.db import models

from apps.accounts.models import User
from apps.clients.models import Client
from apps.squads.models import Squad


class Project(models.Model):
    class Status(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Not Started"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        ON_HOLD = "ON_HOLD", "On Hold"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        Client, on_delete=models.PROTECT, related_name="projects"
    )
    name = models.CharField(max_length=255)
    assigned_pm = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="managed_projects",
        limit_choices_to={"role": User.Role.PROJECT_MANAGER},
    )
    status = models.CharField(
        max_length=50, choices=Status.choices, default=Status.NOT_STARTED
    )
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    actual_end_date = models.DateField(blank=True, null=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.client.name})"


def scope_file_path(instance, filename):
    return f"projects/{instance.project_id}/scopes/{filename}"


class ProjectScope(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ASSIGNED_TO_SQUAD = "ASSIGNED_TO_SQUAD", "Assigned to Squad"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        PAUSED = "PAUSED", "Paused"
        ON_HOLD = "ON_HOLD", "On Hold"
        TESTING_COMPLETED = "TESTING_COMPLETED", "Testing Completed"
        ISSUED_TO_CUSTOMER = "ISSUED_TO_CUSTOMER", "Issued to Customer"

    class ProjectType(models.TextChoices):
        WEB_APP = "WEB_APP", "Web Application"
        IOS_APP = "IOS_APP", "iOS Application"
        ANDROID_APP = "ANDROID_APP", "Android Application"
        NETWORK = "NETWORK", "Network"
        REDTEAM = "REDTEAM", "Redteam Exercise"
        CLOUD = "CLOUD", "Cloud"
        THICK_CLIENT = "THICK_CLIENT", "Thick Client"
        API = "API", "API"
        SOURCE_CODE_REVIEW = "SOURCE_CODE_REVIEW", "Source Code Review"

    class ProjectSize(models.TextChoices):
        SMALL = "SMALL", "Small"
        MEDIUM = "MEDIUM", "Medium"
        LARGE = "LARGE", "Large"
        EXTRA_LARGE = "EXTRA_LARGE", "Extra Large"

    class TestingKind(models.TextChoices):
        BLACKBOX = "BLACKBOX", "Blackbox"
        WHITEBOX = "WHITEBOX", "Whitebox"
        GREYBOX = "GREYBOX", "Greybox"

    class AccessType(models.TextChoices):
        EXTERNAL = "EXTERNAL", "External"
        INTERNAL = "INTERNAL", "Internal"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="scopes"
    )
    name = models.CharField(max_length=255)
    url = models.URLField(blank=True)
    file = models.FileField(upload_to=scope_file_path, blank=True, null=True)
    metadata = models.JSONField(default=dict, blank=True)
    assigned_squad = models.ForeignKey(
        Squad,
        on_delete=models.PROTECT,
        related_name="assigned_scopes",
        blank=True,
        null=True,
    )
    assigned_member = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="assigned_scopes",
        blank=True,
        null=True,
        limit_choices_to={
            "role__in": [
                User.Role.PENTESTER_SENIOR,
                User.Role.PENTESTER_JUNIOR,
                User.Role.PENTESTER_INTERN,
            ]
        },
    )
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    actual_end_date = models.DateField(blank=True, null=True)
    status = models.CharField(
        max_length=50, choices=Status.choices, default=Status.PENDING
    )
    delayed_hours = models.DecimalField(
        max_digits=10, decimal_places=2, default=0.00
    )
    pause_reason = models.TextField(blank=True)
    paused_at = models.DateTimeField(blank=True, null=True)
    notes = models.TextField(blank=True)
    project_type = models.CharField(
        max_length=50, choices=ProjectType.choices, default=ProjectType.WEB_APP
    )
    project_size = models.CharField(
        max_length=50, choices=ProjectSize.choices, default=ProjectSize.MEDIUM
    )
    testing_kind = models.CharField(
        max_length=50, choices=TestingKind.choices, default=TestingKind.BLACKBOX
    )
    access_type = models.CharField(
        max_length=50, choices=AccessType.choices, default=AccessType.EXTERNAL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        print(f"[BACKEND-MODEL] ProjectScope.save() called: name={self.name}, project_id={self.project_id}, metadata={self.metadata}")
        super().save(*args, **kwargs)
        print(f"[BACKEND-MODEL] ProjectScope.save() completed: id={self.id}")

    def __str__(self):
        return f"{self.name} — {self.project.name}"


class ScopeStatusLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scope = models.ForeignKey(
        ProjectScope, on_delete=models.CASCADE, related_name="status_logs"
    )
    changed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="scope_status_changes"
    )
    old_status = models.CharField(max_length=50, choices=ProjectScope.Status.choices, blank=True)
    new_status = models.CharField(max_length=50, choices=ProjectScope.Status.choices)
    reason = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.scope.name}: {self.old_status} → {self.new_status}"


class ScopeDateChangeLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scope = models.ForeignKey(
        ProjectScope, on_delete=models.CASCADE, related_name="date_change_logs"
    )
    changed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="scope_date_changes"
    )
    field_changed = models.CharField(max_length=50)  # "end_date", "start_date"
    old_value = models.DateField(blank=True, null=True)
    new_value = models.DateField(blank=True, null=True)
    reason = models.TextField(blank=True)
    delay_hours_added = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.scope.name}: {self.field_changed} changed"
