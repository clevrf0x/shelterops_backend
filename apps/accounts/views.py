from rest_framework import generics, permissions, status, filters, parsers
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from django.utils import timezone
from datetime import timedelta

from .models import User
from .permissions import IsDepartmentHeadOrAbove, IsAdminOrPentesterOrReadOnly
from .serializers import UserSerializer, UserCreateSerializer, UserListSerializer, ProfileUpdateSerializer
from apps.activity.models import ActivityLog
from apps.activity.utils import log_activity, get_changed_fields, format_changes


class CustomTokenObtainPairView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            user = User.objects.get(email=request.data.get("email"))
            response.data["user"] = UserSerializer(user).data
        return response


class UserListCreateView(generics.ListCreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["first_name", "last_name", "email"]
    ordering_fields = ["first_name", "last_name", "created_at", "role"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return UserCreateSerializer
        return UserListSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        role = self.request.query_params.get("role")
        is_active = self.request.query_params.get("is_active")
        if role:
            queryset = queryset.filter(role=role)
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == "true")
        return queryset

    def perform_create(self, serializer):
        instance = serializer.save()
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.USER,
            target_id=instance.id,
            action=ActivityLog.Action.CREATED,
            new_value=instance.full_name,
            description=f"User '{instance.full_name}' ({instance.email}, {instance.get_role_display()}) was created.",
        )


class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly]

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
                target_type=ActivityLog.TargetType.USER,
                target_id=updated.id,
                action=ActivityLog.Action.UPDATED,
                old_value=format_changes(changes),
                description=f"Updated user '{updated.full_name}': {format_changes(changes)}.",
            )

    def perform_destroy(self, instance):
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.USER,
            target_id=instance.id,
            action=ActivityLog.Action.DELETED,
            old_value=instance.full_name,
            description=f"Deleted user '{instance.full_name}' ({instance.email}).",
        )
        super().perform_destroy(instance)


@api_view(["GET", "PATCH"])
@permission_classes([permissions.IsAuthenticated])
@parser_classes([parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser])
def me_view(request):
    if request.method == "GET":
        return Response(UserSerializer(request.user, context={"request": request}).data)

    # PATCH — self profile update
    user = request.user
    old_photo = user.profile_photo.name if user.profile_photo else None

    serializer = ProfileUpdateSerializer(user, data=request.data, partial=True, context={"request": request})
    if serializer.is_valid():
        updated_user = serializer.save()

        # Clean up old profile photo if replaced
        new_photo = updated_user.profile_photo.name if updated_user.profile_photo else None
        if old_photo and new_photo and old_photo != new_photo:
            from django.core.files.storage import default_storage
            if default_storage.exists(old_photo):
                default_storage.delete(old_photo)

        # Log profile update
        if any(k in request.data or k in request.FILES for k in ["first_name", "last_name", "job_position", "location", "profile_photo"]):
            log_activity(
                actor=user,
                target_type=ActivityLog.TargetType.USER,
                target_id=user.id,
                action=ActivityLog.Action.UPDATED,
                description="Updated their profile.",
            )

        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def change_password_view(request):
    user = request.user
    old_password = request.data.get("old_password")
    new_password = request.data.get("new_password")

    if not old_password or not new_password:
        return Response(
            {"detail": "Both old_password and new_password are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not user.check_password(old_password):
        return Response(
            {"detail": "Current password is incorrect."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user.set_password(new_password)
    user.save()

    log_activity(
        actor=user,
        target_type=ActivityLog.TargetType.USER,
        target_id=user.id,
        action=ActivityLog.Action.UPDATED,
        description="Changed their password.",
    )

    return Response({"detail": "Password changed successfully."}, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def profile_view(request):
    user = request.user

    # Squads
    memberships = []
    for sm in user.squad_memberships.select_related("squad"):
        memberships.append({
            "squad_id": str(sm.squad.id),
            "squad_name": sm.squad.name,
            "is_lead": sm.is_lead,
            "joined_at": sm.joined_at,
        })

    # Active scopes (for pentesters)
    active_scopes = []
    if user.is_pentester:
        from apps.projects.models import ProjectScope
        scopes = ProjectScope.objects.filter(
            assigned_squad__members=user,
            status__in=[
                ProjectScope.Status.PENDING,
                ProjectScope.Status.ASSIGNED_TO_SQUAD,
                ProjectScope.Status.IN_PROGRESS,
                ProjectScope.Status.PAUSED,
                ProjectScope.Status.ON_HOLD,
                ProjectScope.Status.TESTING_COMPLETED,
            ],
        ).select_related("project", "assigned_squad").order_by("end_date")[:10]
        for scope in scopes:
            active_scopes.append({
                "id": str(scope.id),
                "name": scope.name,
                "project_id": str(scope.project.id),
                "project_name": scope.project.name,
                "assigned_squad": scope.assigned_squad.name if scope.assigned_squad else None,
                "status": scope.status,
                "status_display": scope.get_status_display(),
                "end_date": scope.end_date,
                "project_type": scope.get_project_type_display(),
            })

    # Recent activity
    from apps.activity.models import ActivityLog
    recent_activity = []
    for act in ActivityLog.objects.filter(actor=user).select_related("actor").order_by("-timestamp")[:15]:
        recent_activity.append({
            "id": str(act.id),
            "target_type": act.target_type,
            "target_type_display": act.get_target_type_display(),
            "action": act.action,
            "action_display": act.get_action_display(),
            "description": act.description,
            "old_value": act.old_value,
            "new_value": act.new_value,
            "timestamp": act.timestamp,
        })

    # Stats
    from apps.projects.models import ProjectScope
    user_squad_ids = list(user.squads.values_list("id", flat=True))
    stats = {
        "total_assigned_scopes": ProjectScope.objects.filter(assigned_squad_id__in=user_squad_ids).count(),
        "in_progress_scopes": ProjectScope.objects.filter(assigned_squad_id__in=user_squad_ids, status=ProjectScope.Status.IN_PROGRESS).count(),
        "completed_scopes": ProjectScope.objects.filter(assigned_squad_id__in=user_squad_ids, status=ProjectScope.Status.ISSUED_TO_CUSTOMER).count(),
        "paused_scopes": ProjectScope.objects.filter(assigned_squad_id__in=user_squad_ids, status=ProjectScope.Status.PAUSED).count(),
        "on_hold_scopes": ProjectScope.objects.filter(assigned_squad_id__in=user_squad_ids, status=ProjectScope.Status.ON_HOLD).count(),
        "overdue_scopes": ProjectScope.objects.filter(
            assigned_squad_id__in=user_squad_ids,
            end_date__lt=timezone.now().date(),
            status__in=[
                ProjectScope.Status.PENDING,
                ProjectScope.Status.ASSIGNED_TO_SQUAD,
                ProjectScope.Status.IN_PROGRESS,
                ProjectScope.Status.PAUSED,
                ProjectScope.Status.ON_HOLD,
                ProjectScope.Status.TESTING_COMPLETED,
            ],
        ).count(),
    }

    return Response({
        "user": UserSerializer(user, context={"request": request}).data,
        "squads": memberships,
        "active_scopes": active_scopes,
        "recent_activity": recent_activity,
        "stats": stats,
    })
