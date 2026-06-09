from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from datetime import timedelta

from apps.projects.models import Project, ProjectScope
from apps.squads.models import Squad, Holiday
from apps.accounts.models import User


def parse_date_param(date_str):
    from datetime import datetime
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def apply_date_filter(queryset, date_from, date_to):
    """Filter queryset by date intersection on start_date and end_date."""
    date_q = Q()
    if date_from:
        date_q &= Q(end_date__gte=date_from) | Q(end_date__isnull=True)
    if date_to:
        date_q &= Q(start_date__lte=date_to) | Q(start_date__isnull=True)
    if date_q:
        return queryset.filter(date_q)
    return queryset


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    user = request.user
    date_from = parse_date_param(request.query_params.get("date_from"))
    date_to = parse_date_param(request.query_params.get("date_to"))

    # No role-based filtering — all users see all data
    scope_filter = Q()
    project_filter = Q()

    # Base querysets
    projects_qs = Project.objects.filter(project_filter).distinct()
    scopes_qs = ProjectScope.objects.filter(scope_filter)

    # Apply date intersection filter
    if date_from or date_to:
        projects_qs = apply_date_filter(projects_qs, date_from, date_to)
        scopes_qs = apply_date_filter(scopes_qs, date_from, date_to)

    active_projects = projects_qs.filter(status=Project.Status.IN_PROGRESS).count()

    in_progress_scopes = scopes_qs.filter(status=ProjectScope.Status.IN_PROGRESS).count()

    overdue_scopes = scopes_qs.filter(
        end_date__lt=timezone.now().date(),
        status__in=[
            ProjectScope.Status.PENDING,
            ProjectScope.Status.ASSIGNED_TO_SQUAD,
            ProjectScope.Status.IN_PROGRESS,
            ProjectScope.Status.PAUSED,
            ProjectScope.Status.ON_HOLD,
            ProjectScope.Status.TESTING_COMPLETED,
        ],
    ).count()

    completed_scopes = scopes_qs.filter(status=ProjectScope.Status.ISSUED_TO_CUSTOMER).count()

    total_projects = projects_qs.count()
    total_scopes = scopes_qs.count()

    # Project type distribution
    project_type_stats = (
        scopes_qs.values("project_type")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    # Scope status distribution
    scope_status_stats = (
        scopes_qs.values("status")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    # Projects by status
    project_status_stats = (
        projects_qs.values("status")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    # Upcoming deadlines (next 7 days)
    upcoming_deadline = timezone.now().date() + timedelta(days=7)
    upcoming_scopes = scopes_qs.filter(
        end_date__lte=upcoming_deadline,
        end_date__gte=timezone.now().date(),
        status__in=[
            ProjectScope.Status.PENDING,
            ProjectScope.Status.ASSIGNED_TO_SQUAD,
            ProjectScope.Status.IN_PROGRESS,
            ProjectScope.Status.PAUSED,
            ProjectScope.Status.ON_HOLD,
            ProjectScope.Status.TESTING_COMPLETED,
        ],
    ).count()

    return Response({
        "kpi": {
            "active_projects": active_projects,
            "in_progress_scopes": in_progress_scopes,
            "overdue_scopes": overdue_scopes,
            "completed_scopes": completed_scopes,
            "total_projects": total_projects,
            "total_scopes": total_scopes,
            "upcoming_deadlines": upcoming_scopes,
        },
        "project_type_distribution": [
            {"type": item["project_type"], "count": item["count"]} for item in project_type_stats
        ],
        "scope_status_distribution": [
            {"status": item["status"], "count": item["count"]} for item in scope_status_stats
        ],
        "project_status_distribution": [
            {"status": item["status"], "count": item["count"]} for item in project_status_stats
        ],
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def squad_workload(request):
    user = request.user
    date_from = parse_date_param(request.query_params.get("date_from"))
    date_to = parse_date_param(request.query_params.get("date_to"))

    squads = Squad.objects.all()

    data = []
    for squad in squads:
        scopes = ProjectScope.objects.filter(assigned_squad=squad)
        if date_from or date_to:
            scopes = apply_date_filter(scopes, date_from, date_to)
        data.append({
            "squad_id": str(squad.id),
            "squad_name": squad.name,
            "member_count": squad.member_count,
            "total_scopes": scopes.count(),
            "pending": scopes.filter(status__in=[
                ProjectScope.Status.PENDING,
                ProjectScope.Status.ASSIGNED_TO_SQUAD,
            ]).count(),
            "in_progress": scopes.filter(status=ProjectScope.Status.IN_PROGRESS).count(),
            "paused": scopes.filter(status__in=[ProjectScope.Status.PAUSED, ProjectScope.Status.ON_HOLD]).count(),
            "completed": scopes.filter(status__in=[
                ProjectScope.Status.TESTING_COMPLETED,
                ProjectScope.Status.ISSUED_TO_CUSTOMER,
            ]).count(),
        })

    return Response(data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def project_timeline(request):
    user = request.user
    date_from = parse_date_param(request.query_params.get("date_from"))
    date_to = parse_date_param(request.query_params.get("date_to"))

    projects = Project.objects.all()

    if date_from or date_to:
        projects = apply_date_filter(projects, date_from, date_to)

    data = []
    for project in projects.order_by("-created_at")[:20]:
        scopes_data = []
        for scope in project.scopes.all():
            scopes_data.append({
                "scope_id": str(scope.id),
                "scope_name": scope.name,
                "start_date": scope.start_date,
                "end_date": scope.end_date,
                "status": scope.status,
                "assigned_squad": scope.assigned_squad.name if scope.assigned_squad else None,
            })
        data.append({
            "project_id": str(project.id),
            "project_name": project.name,
            "client_name": project.client.name,
            "start_date": project.start_date,
            "end_date": project.end_date,
            "status": project.status,
            "scopes": scopes_data,
        })

    return Response(data)


def _serialize_scope(scope):
    return {
        "id": str(scope.id),
        "name": scope.name,
        "project_name": scope.project.name,
        "project_id": str(scope.project.id),
        "assigned_squad": scope.assigned_squad.name if scope.assigned_squad else None,
        "assigned_squad_id": str(scope.assigned_squad.id) if scope.assigned_squad else None,
        "assigned_member": scope.assigned_member.full_name if scope.assigned_member else None,
        "assigned_member_id": str(scope.assigned_member.id) if scope.assigned_member else None,
        "status": scope.status,
        "status_display": scope.get_status_display(),
        "start_date": scope.start_date,
        "end_date": scope.end_date,
        "project_type": scope.get_project_type_display(),
        "project_size": scope.get_project_size_display(),
        "testing_kind": scope.get_testing_kind_display(),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_assignments(request):
    user = request.user
    date_from = parse_date_param(request.query_params.get("date_from"))
    date_to = parse_date_param(request.query_params.get("date_to"))
    try:
        limit = int(request.query_params.get("limit", 10))
    except (ValueError, TypeError):
        limit = 10

    response_data = {
        "scopes": [],
        "squads": [
            {"id": str(s.id), "name": s.name}
            for s in user.squads.all()
        ],
        "individual_scopes": [],
        "projects": [],
    }

    # Squad scopes (backward-compatible key used by dashboard widget)
    user_squad_ids = list(user.squads.values_list("id", flat=True))
    if user_squad_ids:
        squad_scopes = ProjectScope.objects.filter(
            assigned_squad_id__in=user_squad_ids
        ).select_related("project", "assigned_squad", "assigned_member")
    else:
        squad_scopes = ProjectScope.objects.none()

    if date_from or date_to:
        squad_scopes = apply_date_filter(squad_scopes, date_from, date_to)

    squad_scopes_qs = squad_scopes.order_by("-created_at")
    if limit > 0:
        squad_scopes_qs = squad_scopes_qs[:limit]

    response_data["scopes"] = [_serialize_scope(scope) for scope in squad_scopes_qs]

    if user.is_pentester:
        individual = ProjectScope.objects.filter(
            assigned_member=user
        ).select_related("project", "assigned_squad", "assigned_member")

        if date_from or date_to:
            individual = apply_date_filter(individual, date_from, date_to)

        individual_qs = individual.order_by("-created_at")
        if limit > 0:
            individual_qs = individual_qs[:limit]

        response_data["individual_scopes"] = [_serialize_scope(scope) for scope in individual_qs]

    if user.is_project_manager:
        projects = Project.objects.filter(
            assigned_pm=user
        ).select_related("client")

        if date_from or date_to:
            projects = apply_date_filter(projects, date_from, date_to)

        projects_qs = projects.order_by("-created_at")
        if limit > 0:
            projects_qs = projects_qs[:limit]

        projects_data = []
        for project in projects_qs:
            project_scopes = project.scopes.all()
            if date_from or date_to:
                project_scopes = apply_date_filter(project_scopes, date_from, date_to)
            projects_data.append({
                "id": str(project.id),
                "name": project.name,
                "client_name": project.client.name,
                "client_id": str(project.client.id),
                "status": project.status,
                "status_display": project.get_status_display(),
                "start_date": project.start_date,
                "end_date": project.end_date,
                "scope_count": project_scopes.count(),
                "in_progress_scopes": project_scopes.filter(
                    status=ProjectScope.Status.IN_PROGRESS
                ).count(),
            })
        response_data["projects"] = projects_data

    return Response(response_data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def calendar_data(request):
    user = request.user
    month_str = request.query_params.get("month")  # YYYY-MM format

    # Base queryset — all scopes with dates
    scopes = ProjectScope.objects.exclude(
        start_date__isnull=True, end_date__isnull=True
    ).select_related("project", "assigned_squad", "assigned_member")

    # No role-based filtering — all users see all calendar data

    # Optional month filter for performance
    if month_str:
        from datetime import datetime
        try:
            month_date = datetime.strptime(month_str, "%Y-%m").date()
            month_start = month_date.replace(day=1)
            from calendar import monthrange
            _, month_days = monthrange(month_date.year, month_date.month)
            month_end = month_date.replace(day=month_days)
            # Include scopes that overlap with this month at all
            scopes = scopes.exclude(end_date__lt=month_start).exclude(start_date__gt=month_end)
        except ValueError:
            pass

    # Fetch holidays for the month range (and a bit of padding for overlapping months)
    holiday_list = []
    if month_str:
        from datetime import datetime
        try:
            month_date = datetime.strptime(month_str, "%Y-%m").date()
            month_start = month_date.replace(day=1)
            from calendar import monthrange
            _, month_days = monthrange(month_date.year, month_date.month)
            month_end = month_date.replace(day=month_days)
            holiday_list = list(
                Holiday.objects.filter(date__gte=month_start, date__lte=month_end)
                .values("date", "name", "country")
            )
        except ValueError:
            pass

    data = []
    for scope in scopes.order_by("start_date"):
        data.append({
            "id": str(scope.id),
            "name": scope.name,
            "start_date": scope.start_date,
            "end_date": scope.end_date,
            "project_name": scope.project.name,
            "project_id": str(scope.project.id),
            "assigned_squad": {
                "id": str(scope.assigned_squad.id),
                "name": scope.assigned_squad.name,
                "country": scope.assigned_squad.country,
            } if scope.assigned_squad else None,
            "assigned_member": {
                "id": str(scope.assigned_member.id),
                "full_name": scope.assigned_member.full_name,
            } if scope.assigned_member else None,
            "status": scope.status,
            "status_display": scope.get_status_display(),
        })

    return Response({"scopes": data, "holidays": holiday_list})
