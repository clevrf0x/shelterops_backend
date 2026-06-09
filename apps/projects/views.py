from decimal import Decimal
from rest_framework import generics, permissions, status, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from django.utils import timezone
from datetime import timedelta

from .models import Project, ProjectScope, ScopeStatusLog, ScopeDateChangeLog
from .serializers import (
    ProjectListSerializer, ProjectDetailSerializer, ProjectScopeSerializer,
    ScopeStatusLogSerializer, ScopeDateChangeLogSerializer,
)
from .utils import calculate_end_date
from apps.accounts.permissions import IsAdminOrPentesterOrReadOnly, IsAdminOrPentesterOrPMOrReadOnly
from apps.activity.models import ActivityLog
from apps.activity.utils import log_activity, get_changed_fields, format_changes, notify_scope_stakeholders


class ProjectListCreateView(generics.ListCreateAPIView):
    queryset = Project.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "client", "assigned_pm"]
    search_fields = ["name", "client__name"]
    ordering_fields = ["start_date", "end_date", "created_at", "name"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ProjectDetailSerializer
        return ProjectListSerializer

    def perform_create(self, serializer):
        instance = serializer.save()
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.PROJECT,
            target_id=instance.id,
            action=ActivityLog.Action.CREATED,
            new_value=instance.name,
            description=f"Project '{instance.name}' was created.",
            related_project=instance,
            related_client=instance.client,
        )


class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Project.objects.prefetch_related("scopes")
    serializer_class = ProjectDetailSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly]

    def update(self, request, *args, **kwargs):
        # Project Managers cannot change squad/member assignments
        if request.user.is_project_manager:
            if hasattr(request.data, "copy"):
                request._mutable_data = request.data.copy()
                request._mutable_data.pop("assigned_squad_id", None)
                request._mutable_data.pop("assigned_member_id", None)
                request._full_data = request._mutable_data
            else:
                request.data.pop("assigned_squad_id", None)
                request.data.pop("assigned_member_id", None)
        return super().update(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        # Project Managers cannot change squad/member assignments
        if request.user.is_project_manager:
            mutable = hasattr(request.data, "copy")
            if mutable:
                data = request.data.copy()
                data.pop("assigned_squad_id", None)
                data.pop("assigned_member_id", None)
                request._full_data = data
            else:
                request.data.pop("assigned_squad_id", None)
                request.data.pop("assigned_member_id", None)
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        instance = self.get_object()
        old_data = {field: getattr(instance, field, None) for field in serializer.validated_data.keys()}
        updated = serializer.save()
        changes = {}
        for field, old_val in old_data.items():
            new_val = getattr(updated, field, None)
            if old_val != new_val:
                changes[field] = (old_val, new_val)
        if changes:
            log_activity(
                actor=self.request.user,
                target_type=ActivityLog.TargetType.PROJECT,
                target_id=updated.id,
                action=ActivityLog.Action.UPDATED,
                old_value=format_changes(changes),
                description=f"Updated project '{updated.name}': {format_changes(changes)}.",
                related_project=updated,
                related_client=updated.client,
            )

    def perform_destroy(self, instance):
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.PROJECT,
            target_id=instance.id,
            action=ActivityLog.Action.DELETED,
            old_value=instance.name,
            description=f"Deleted project '{instance.name}'.",
            related_project=instance,
            related_client=instance.client,
        )
        super().perform_destroy(instance)


class ScopeListCreateView(generics.ListCreateAPIView):
    queryset = ProjectScope.objects.select_related("project", "assigned_squad", "assigned_member")
    serializer_class = ProjectScopeSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        "status", "project_type", "project_size",
        "testing_kind", "access_type", "assigned_squad", "project"
    ]
    search_fields = ["name", "project__name"]
    ordering_fields = ["start_date", "end_date", "created_at", "status"]

    def create(self, request, *args, **kwargs):
        print(f"[BACKEND-VIEW] Request data: {request.data}")
        # Project Managers cannot assign squads/members during scope creation
        if request.user.is_project_manager:
            squad_id = request.data.get("assigned_squad_id")
            member_id = request.data.get("assigned_member_id")
            if squad_id or member_id:
                return Response(
                    {"detail": "Project Managers are not allowed to assign squads or members."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        serializer = self.get_serializer(data=request.data)
        print(f"[BACKEND-VIEW] Serializer initialized")
        is_valid = serializer.is_valid()
        print(f"[BACKEND-VIEW] Serializer is_valid: {is_valid}")
        if not is_valid:
            print(f"[BACKEND-VIEW] Serializer errors: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        print(f"[BACKEND-VIEW] Validated data: {serializer.validated_data}")
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        print(f"[BACKEND-VIEW] Scope created successfully: {serializer.data.get('id')}")
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)


class ScopeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ProjectScope.objects.select_related("project", "assigned_squad", "assigned_member").prefetch_related("status_logs__changed_by", "date_change_logs__changed_by")
    serializer_class = ProjectScopeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [permissions.IsAuthenticated(), IsAdminOrPentesterOrPMOrReadOnly()]
        return [permissions.IsAuthenticated()]

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        # Project Managers cannot change squad/member assignments
        if request.user.is_project_manager:
            squad_id = request.data.get("assigned_squad_id")
            member_id = request.data.get("assigned_member_id")
            if squad_id or member_id:
                return Response(
                    {"detail": "Project Managers are not allowed to assign squads or members."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def perform_update(self, serializer):
        instance = self.get_object()
        old_data = {field: getattr(instance, field, None) for field in serializer.validated_data.keys()}
        updated = serializer.save()
        changes = {}
        for field, old_val in old_data.items():
            new_val = getattr(updated, field, None)
            if old_val != new_val:
                changes[field] = (old_val, new_val)
        if changes:
            log_activity(
                actor=self.request.user,
                target_type=ActivityLog.TargetType.SCOPE,
                target_id=updated.id,
                action=ActivityLog.Action.UPDATED,
                old_value=format_changes(changes),
                description=f"Updated scope '{updated.name}' in project '{updated.project.name}': {format_changes(changes)}.",
                related_scope=updated,
                related_project=updated.project,
            )

    def perform_destroy(self, instance):
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.SCOPE,
            target_id=instance.id,
            action=ActivityLog.Action.DELETED,
            old_value=instance.name,
            description=f"Deleted scope '{instance.name}' from project '{instance.project.name}'.",
            related_scope=instance,
            related_project=instance.project,
        )
        super().perform_destroy(instance)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly])
def assign_scope(request, pk):
    if request.user.is_project_manager:
        return Response(
            {"detail": "Project Managers are not allowed to assign squads or members."},
            status=status.HTTP_403_FORBIDDEN,
        )
    scope = get_object_or_404(ProjectScope, pk=pk)
    squad_id = request.data.get("assigned_squad_id")
    member_id = request.data.get("assigned_member_id")

    old_squad = scope.assigned_squad
    old_member = scope.assigned_member

    if squad_id:
        from apps.squads.models import Squad
        scope.assigned_squad = get_object_or_404(Squad, pk=squad_id)
    if member_id:
        from apps.accounts.models import User
        scope.assigned_member = get_object_or_404(User, pk=member_id)

    scope.save()

    changes = []
    if squad_id and (not old_squad or str(old_squad.id) != str(squad_id)):
        changes.append(f"squad: '{old_squad.name if old_squad else 'Unassigned'}' → '{scope.assigned_squad.name}'")
    if member_id and (not old_member or str(old_member.id) != str(member_id)):
        changes.append(f"member: '{old_member.full_name if old_member else 'Unassigned'}' → '{scope.assigned_member.full_name}'")

    if changes:
        log_activity(
            actor=request.user,
            target_type=ActivityLog.TargetType.SCOPE,
            target_id=scope.id,
            action=ActivityLog.Action.ASSIGNED,
            old_value=old_squad.name if old_squad else "Unassigned",
            new_value=scope.assigned_squad.name if scope.assigned_squad else "Unassigned",
            description=f"Assigned scope '{scope.name}': {', '.join(changes)}.",
            related_scope=scope,
            related_project=scope.project,
        )
        notify_scope_stakeholders(
            scope=scope,
            notification_type="ASSIGNMENT",
            title=f"Scope '{scope.name}' assignment updated",
            message=f"{' | '.join(changes)} in project '{scope.project.name}'.",
            exclude_user=request.user,
        )

    return Response(ProjectScopeSerializer(scope).data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly])
def change_scope_status(request, pk):
    scope = get_object_or_404(ProjectScope, pk=pk)
    new_status = request.data.get("status")
    reason = request.data.get("reason", "")

    if not new_status or new_status not in dict(ProjectScope.Status.choices):
        return Response({"detail": "Invalid status."}, status=status.HTTP_400_BAD_REQUEST)

    old_status = scope.status
    if old_status == new_status:
        return Response({"detail": "New status is same as current status."}, status=status.HTTP_400_BAD_REQUEST)

    scope.status = new_status
    if new_status == ProjectScope.Status.PAUSED:
        scope.paused_at = timezone.now()
        scope.pause_reason = reason or "Paused without reason"
    elif old_status == ProjectScope.Status.PAUSED and new_status != ProjectScope.Status.PAUSED:
        if scope.paused_at:
            paused_duration = timezone.now() - scope.paused_at
            paused_hours = Decimal(paused_duration.total_seconds()) / Decimal(3600)
            scope.delayed_hours += paused_hours
        scope.paused_at = None
        scope.pause_reason = ""
    if new_status == ProjectScope.Status.ISSUED_TO_CUSTOMER and not scope.actual_end_date:
        scope.actual_end_date = timezone.now().date()

    scope.save()

    ScopeStatusLog.objects.create(
        scope=scope,
        changed_by=request.user,
        old_status=old_status,
        new_status=new_status,
        reason=reason,
    )

    log_activity(
        actor=request.user,
        target_type=ActivityLog.TargetType.SCOPE,
        target_id=scope.id,
        action=ActivityLog.Action.STATUS_CHANGED,
        old_value=scope.get_old_status_display() if hasattr(scope, 'get_old_status_display') else old_status,
        new_value=scope.get_status_display(),
        description=f"Changed status of scope '{scope.name}' from '{dict(ProjectScope.Status.choices).get(old_status, old_status)}' to '{dict(ProjectScope.Status.choices).get(new_status, new_status)}'. Reason: {reason or 'No reason provided'}.",
        related_scope=scope,
        related_project=scope.project,
    )
    notify_scope_stakeholders(
        scope=scope,
        notification_type="STATUS_CHANGE",
        title=f"Scope '{scope.name}' status changed",
        message=f"Status changed from '{dict(ProjectScope.Status.choices).get(old_status, old_status)}' to '{dict(ProjectScope.Status.choices).get(new_status, new_status)}'. Reason: {reason or 'No reason provided'}.",
        exclude_user=request.user,
    )

    return Response(ProjectScopeSerializer(scope).data)


def _parse_date(value):
    from datetime import datetime
    try:
        return datetime.strptime(value, "%Y-%m-%d").date() if value else None
    except (ValueError, TypeError):
        return None


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly])
def change_scope_date(request, pk):
    scope = get_object_or_404(ProjectScope, pk=pk)
    reason = request.data.get("reason", "")

    # Batch mode: update both start_date and end_date at once
    batch_start = request.data.get("start_date") if "start_date" in request.data else None
    batch_end = request.data.get("end_date") if "end_date" in request.data else None
    has_batch = batch_start is not None or batch_end is not None

    if has_batch:
        parsed_start = _parse_date(batch_start) if batch_start is not None else scope.start_date
        parsed_end = _parse_date(batch_end) if batch_end is not None else scope.end_date
        if (batch_start is not None and batch_start and parsed_start is None) or (
            batch_end is not None and batch_end and parsed_end is None
        ):
            return Response({"detail": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

        old_start = scope.start_date
        old_end = scope.end_date

        # Calculate delay delta for end_date change
        delay_hours = Decimal("0.00")
        if old_end and parsed_end:
            delta = parsed_end - old_end
            delay_hours = Decimal(delta.days) * Decimal(24)

        scope.start_date = parsed_start
        scope.end_date = parsed_end
        scope.delayed_hours += delay_hours
        if scope.delayed_hours < 0:
            scope.delayed_hours = Decimal("0.00")
        scope.save()

        changed_fields = []
        if old_start != parsed_start:
            ScopeDateChangeLog.objects.create(
                scope=scope,
                changed_by=request.user,
                field_changed="start_date",
                old_value=old_start,
                new_value=parsed_start,
                reason=reason,
                delay_hours_added=Decimal("0.00"),
            )
            changed_fields.append(f"start date '{old_start or '—'}' → '{parsed_start or '—'}'")
        if old_end != parsed_end:
            ScopeDateChangeLog.objects.create(
                scope=scope,
                changed_by=request.user,
                field_changed="end_date",
                old_value=old_end,
                new_value=parsed_end,
                reason=reason,
                delay_hours_added=delay_hours,
            )
            changed_fields.append(f"end date '{old_end or '—'}' → '{parsed_end or '—'}'")

        description = f"Changed dates of scope '{scope.name}': {', '.join(changed_fields)}. Reason: {reason or 'No reason provided'}."
        log_activity(
            actor=request.user,
            target_type=ActivityLog.TargetType.SCOPE,
            target_id=scope.id,
            action=ActivityLog.Action.UPDATED,
            old_value=str(old_start) if old_start else "(none)" + " / " + str(old_end) if old_end else "(none)",
            new_value=str(parsed_start) if parsed_start else "(none)" + " / " + str(parsed_end) if parsed_end else "(none)",
            description=description,
            related_scope=scope,
            related_project=scope.project,
        )
        notify_scope_stakeholders(
            scope=scope,
            notification_type="STATUS_CHANGE",
            title=f"Scope '{scope.name}' dates changed",
            message=f"Dates changed. Reason: {reason or 'No reason provided'}.",
            exclude_user=request.user,
        )
        return Response(ProjectScopeSerializer(scope).data)

    # Legacy single-field mode
    field_changed = request.data.get("field_changed")
    new_value = request.data.get("new_value")

    if field_changed not in ["start_date", "end_date"]:
        return Response({"detail": "field_changed must be start_date or end_date."}, status=status.HTTP_400_BAD_REQUEST)

    old_value = getattr(scope, field_changed)

    parsed_new = _parse_date(new_value)
    if new_value and parsed_new is None:
        return Response({"detail": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

    # Calculate delay delta when end_date changes (positive = pushed later, negative = moved earlier)
    delay_hours = Decimal("0.00")
    if field_changed == "end_date" and old_value and parsed_new:
        delta = parsed_new - old_value
        delay_hours = Decimal(delta.days) * Decimal(24)

    setattr(scope, field_changed, parsed_new)
    if field_changed == "end_date":
        scope.delayed_hours += delay_hours
        if scope.delayed_hours < 0:
            scope.delayed_hours = Decimal("0.00")
    scope.save()

    ScopeDateChangeLog.objects.create(
        scope=scope,
        changed_by=request.user,
        field_changed=field_changed,
        old_value=old_value,
        new_value=parsed_new,
        reason=reason,
        delay_hours_added=delay_hours,
    )

    log_activity(
        actor=request.user,
        target_type=ActivityLog.TargetType.SCOPE,
        target_id=scope.id,
        action=ActivityLog.Action.UPDATED,
        old_value=str(old_value) if old_value else "(none)",
        new_value=str(parsed_new) if parsed_new else "(none)",
        description=f"Changed {field_changed.replace('_', ' ')} of scope '{scope.name}' from '{old_value or '—'}' to '{parsed_new or '—'}'. Reason: {reason or 'No reason provided'}.",
        related_scope=scope,
        related_project=scope.project,
    )
    notify_scope_stakeholders(
        scope=scope,
        notification_type="STATUS_CHANGE",
        title=f"Scope '{scope.name}' date changed",
        message=f"{field_changed.replace('_', ' ').title()} changed from '{old_value or '—'}' to '{parsed_new or '—'}'. Reason: {reason or 'No reason provided'}.",
        exclude_user=request.user,
    )

    return Response(ProjectScopeSerializer(scope).data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly])
def calculate_scope_end_date(request):
    start_date_str = request.data.get("start_date")
    working_days = request.data.get("working_days")
    country = request.data.get("country")

    if not start_date_str or working_days is None:
        return Response(
            {"detail": "start_date and working_days are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        working_days = int(working_days)
        if working_days < 1:
            raise ValueError
    except (ValueError, TypeError):
        return Response(
            {"detail": "working_days must be a positive integer."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    from datetime import datetime
    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return Response(
            {"detail": "Invalid start_date format. Use YYYY-MM-DD."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    end_date = calculate_end_date(start_date, working_days, country)
    return Response({"end_date": end_date.isoformat() if end_date else None})


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly])
def check_squad_overlap(request):
    """Check if any squad member has overlapping active scope assignments."""
    squad_id = request.query_params.get("squad_id")
    start_date_str = request.query_params.get("start_date")
    end_date_str = request.query_params.get("end_date")
    exclude_scope_id = request.query_params.get("exclude_scope_id")

    if not squad_id or not start_date_str:
        return Response(
            {"detail": "squad_id and start_date are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    from datetime import datetime
    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date() if end_date_str else None
    except (ValueError, TypeError):
        return Response(
            {"detail": "Invalid date format. Use YYYY-MM-DD."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    from apps.squads.models import Squad
    squad = get_object_or_404(Squad, pk=squad_id)
    member_ids = [m.id for m in squad.members.all()]

    if not member_ids:
        return Response({"overlaps": []})

    # Active statuses: anything before final delivery
    active_statuses = [
        ProjectScope.Status.PENDING,
        ProjectScope.Status.ASSIGNED_TO_SQUAD,
        ProjectScope.Status.IN_PROGRESS,
        ProjectScope.Status.PAUSED,
        ProjectScope.Status.ON_HOLD,
        ProjectScope.Status.TESTING_COMPLETED,
    ]

    queryset = ProjectScope.objects.filter(
        assigned_member_id__in=member_ids,
        status__in=active_statuses,
    )

    if exclude_scope_id:
        queryset = queryset.exclude(id=exclude_scope_id)

    # Date overlap: existing[start_date, end_date] intersects with query[start_date, end_date]
    # Overlap condition: a.start <= b.end AND b.start <= a.end
    # Handle null end_dates as "ongoing" — treat as very far in the future
    from django.db.models import Q

    # Case 1: Existing scope has end_date, query has end_date
    # Case 2: Existing scope has no end_date (ongoing)
    # Case 3: Query has no end_date (ongoing)

    overlap_filter = Q(start_date__lte=end_date if end_date else start_date)
    if end_date:
        # Existing end_date is null OR existing end_date >= query start_date
        overlap_filter &= Q(end_date__isnull=True) | Q(end_date__gte=start_date)
    else:
        # Query has no end_date — any scope that starts on or before query start_date
        overlap_filter &= Q(end_date__isnull=True) | Q(end_date__gte=start_date)

    queryset = queryset.filter(overlap_filter)

    overlaps = []
    for scope in queryset.select_related("assigned_member", "project"):
        overlaps.append({
            "member_id": str(scope.assigned_member.id),
            "member_name": scope.assigned_member.full_name,
            "scope_id": str(scope.id),
            "scope_name": scope.name,
            "project_name": scope.project.name,
            "start_date": scope.start_date,
            "end_date": scope.end_date,
            "status": scope.status,
            "status_display": scope.get_status_display(),
        })

    return Response({"overlaps": overlaps})


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def scope_status_logs(request, pk):
    scope = get_object_or_404(ProjectScope, pk=pk)
    logs = scope.status_logs.all()
    serializer = ScopeStatusLogSerializer(logs, many=True)
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def scope_date_change_logs(request, pk):
    scope = get_object_or_404(ProjectScope, pk=pk)
    logs = scope.date_change_logs.all()
    serializer = ScopeDateChangeLogSerializer(logs, many=True)
    return Response(serializer.data)
