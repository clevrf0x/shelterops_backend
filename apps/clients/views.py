from rest_framework import generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from .models import Client
from .serializers import ClientSerializer, ClientDetailSerializer
from apps.accounts.permissions import IsAdminOrPentesterOrPMOrReadOnly
from apps.activity.models import ActivityLog
from apps.activity.utils import log_activity, get_changed_fields, format_changes


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def client_industries(request):
    industries = (
        Client.objects.exclude(industry="")
        .values_list("industry", flat=True)
        .distinct()
        .order_by("industry")
    )
    return Response(list(industries))


class ClientListCreateView(generics.ListCreateAPIView):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly]
    search_fields = ["name", "contact_email", "industry", "address"]
    filterset_fields = ["industry"]
    ordering_fields = ["name", "created_at"]

    def perform_create(self, serializer):
        instance = serializer.save()
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.CLIENT,
            target_id=instance.id,
            action=ActivityLog.Action.CREATED,
            new_value=instance.name,
            description=f"Client '{instance.name}' was created.",
            related_client=instance,
        )


class ClientDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Client.objects.prefetch_related("projects", "projects__scopes")
    permission_classes = [permissions.IsAuthenticated, IsAdminOrPentesterOrPMOrReadOnly]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return ClientDetailSerializer
        return ClientSerializer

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
                target_type=ActivityLog.TargetType.CLIENT,
                target_id=updated.id,
                action=ActivityLog.Action.UPDATED,
                old_value=format_changes(changes),
                description=f"Updated client '{updated.name}': {format_changes(changes)}.",
                related_client=updated,
            )

    def perform_destroy(self, instance):
        log_activity(
            actor=self.request.user,
            target_type=ActivityLog.TargetType.CLIENT,
            target_id=instance.id,
            action=ActivityLog.Action.DELETED,
            old_value=instance.name,
            description=f"Deleted client '{instance.name}'.",
            related_client=instance,
        )
        super().perform_destroy(instance)
