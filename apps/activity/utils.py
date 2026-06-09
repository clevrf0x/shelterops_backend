import re
from typing import Optional
from apps.accounts.models import User
from .models import ActivityLog


MENTION_PATTERN = re.compile(r"@([\w.+-]+@[\w.-]+\.[\w]{2,})")


def parse_mentions(content: str):
    """Extract email mentions from comment content. Returns a set of matched User objects."""
    if not content:
        return set()

    emails = set(MENTION_PATTERN.findall(content))
    if not emails:
        return set()

    users = User.objects.filter(email__in=list(emails))
    return set(users)


def log_activity(
    *,
    actor: Optional[User],
    target_type: str,
    target_id,
    action: str,
    old_value: str = "",
    new_value: str = "",
    description: str = "",
    related_project=None,
    related_scope=None,
    related_client=None,
):
    """Create an ActivityLog entry. All params are keyword-only for clarity."""
    return ActivityLog.objects.create(
        actor=actor,
        target_type=target_type,
        target_id=target_id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        description=description,
        related_project=related_project,
        related_scope=related_scope,
        related_client=related_client,
    )


def get_changed_fields(old_instance, new_data: dict, serializer_fields: list) -> dict:
    """Compare old instance values against new_data dict. Return dict of changed field -> (old, new)."""
    changes = {}
    for field in serializer_fields:
        old_val = getattr(old_instance, field, None)
        new_val = new_data.get(field)
        # Handle None vs empty string normalization
        if old_val is None and (new_val == "" or new_val is None):
            continue
        if old_val != new_val:
            changes[field] = (old_val, new_val)
    return changes


def format_changes(changes: dict) -> str:
    """Format a changes dict into a human-readable description string."""
    parts = []
    for field, (old, new) in changes.items():
        old_str = str(old) if old is not None else "(none)"
        new_str = str(new) if new is not None else "(none)"
        parts.append(f"{field}: '{old_str}' → '{new_str}'")
    return "; ".join(parts)


def notify_scope_stakeholders(scope, notification_type, title, message, exclude_user=None):
    """Create notifications for all stakeholders of a scope (PM, squad members, assigned member)."""
    from .models import Notification

    recipients = set()

    # Project PM
    if scope.project and scope.project.assigned_pm:
        recipients.add(scope.project.assigned_pm)

    # Squad members
    if scope.assigned_squad:
        for member in scope.assigned_squad.members.all():
            recipients.add(member)

    # Assigned member
    if scope.assigned_member:
        recipients.add(scope.assigned_member)

    # Exclude the actor (person who triggered the action)
    if exclude_user and exclude_user in recipients:
        recipients.remove(exclude_user)

    for user in recipients:
        Notification.objects.create(
            recipient=user,
            notification_type=notification_type,
            title=title,
            message=message,
            related_project=scope.project,
            related_scope=scope,
        )
