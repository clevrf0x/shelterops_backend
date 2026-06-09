from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import Squad, SquadMembership, Holiday
from .serializers import (
    SquadSerializer, SquadDetailSerializer, SquadMembershipSerializer, HolidaySerializer
)
from apps.accounts.models import User
from apps.accounts.permissions import IsAdminOrPentesterOrReadOnly
from apps.activity.models import ActivityLog
from apps.activity.utils import log_activity, get_changed_fields, format_changes


class SquadListCreateView(generics.ListCreateAPIView):
    queryset = Squad.objects.all()
    serializer_class = SquadSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly]
    search_fields = ["name"]
    filterset_fields = ["country"]
    ordering_fields = ["name", "created_at"]

    def perform_create(self, serializer):
        instance = serializer.save()
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.SQUAD,
            target_id=instance.id,
            action=ActivityLog.Action.CREATED,
            new_value=instance.name,
            description=f"Squad '{instance.name}' was created.",
        )


class SquadDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Squad.objects.all()
    serializer_class = SquadDetailSerializer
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
                target_type=ActivityLog.TargetType.SQUAD,
                target_id=updated.id,
                action=ActivityLog.Action.UPDATED,
                old_value=format_changes(changes),
                description=f"Updated squad '{updated.name}': {format_changes(changes)}.",
            )

    def perform_destroy(self, instance):
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.SQUAD,
            target_id=instance.id,
            action=ActivityLog.Action.DELETED,
            old_value=instance.name,
            description=f"Deleted squad '{instance.name}'.",
        )
        super().perform_destroy(instance)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly])
def add_squad_member(request, pk):
    squad = get_object_or_404(Squad, pk=pk)
    user_id = request.data.get("user_id")
    is_lead = request.data.get("is_lead", False)
    user = get_object_or_404(User, pk=user_id)

    membership, created = SquadMembership.objects.get_or_create(
        squad=squad, user=user, defaults={"is_lead": is_lead}
    )
    if not created:
        membership.is_lead = is_lead
        membership.save()

    action_type = ActivityLog.Action.ASSIGNED
    if created:
        desc = f"Added {user.full_name} to squad '{squad.name}'" + (" as lead." if is_lead else ".")
    else:
        desc = f"Updated {user.full_name}'s role in squad '{squad.name}'" + (" to lead." if is_lead else ".")

    log_activity(
        actor=request.user,
        target_type=ActivityLog.TargetType.SQUAD,
        target_id=squad.id,
        action=action_type,
        new_value=user.full_name,
        description=desc,
    )

    return Response(SquadMembershipSerializer(membership).data, status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@permission_classes([permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly])
def remove_squad_member(request, pk):
    squad = get_object_or_404(Squad, pk=pk)
    user_id = request.data.get("user_id")
    user = get_object_or_404(User, pk=user_id)
    SquadMembership.objects.filter(squad=squad, user=user).delete()

    log_activity(
        actor=request.user,
        target_type=ActivityLog.TargetType.SQUAD,
        target_id=squad.id,
        action=ActivityLog.Action.ASSIGNED,
        old_value=user.full_name,
        description=f"Removed {user.full_name} from squad '{squad.name}'.",
    )

    return Response(status=status.HTTP_204_NO_CONTENT)


class HolidayListCreateView(generics.ListCreateAPIView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrReadOnly]
    filterset_fields = ["country"]
    search_fields = ["name"]
    ordering_fields = ["date", "name"]

    def perform_create(self, serializer):
        instance = serializer.save()
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.HOLIDAY,
            target_id=instance.id,
            action=ActivityLog.Action.CREATED,
            new_value=instance.name,
            description=f"Holiday '{instance.name}' on {instance.date} ({instance.get_country_display()}) was created.",
        )


class HolidayDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer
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
                target_type=ActivityLog.TargetType.HOLIDAY,
                target_id=updated.id,
                action=ActivityLog.Action.UPDATED,
                old_value=format_changes(changes),
                description=f"Updated holiday '{updated.name}': {format_changes(changes)}.",
            )

    def perform_destroy(self, instance):
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.HOLIDAY,
            target_id=instance.id,
            action=ActivityLog.Action.DELETED,
            old_value=instance.name,
            description=f"Deleted holiday '{instance.name}' on {instance.date}.",
        )
        super().perform_destroy(instance)
