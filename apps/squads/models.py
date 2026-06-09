import uuid
from django.db import models

from apps.accounts.models import User


class Squad(models.Model):
    class Country(models.TextChoices):
        UAE = "UAE", "UAE"
        INDIA = "INDIA", "India"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    country = models.CharField(
        max_length=10, choices=Country.choices, default=Country.UAE
    )
    members = models.ManyToManyField(
        User,
        through="SquadMembership",
        related_name="squads",
        limit_choices_to={
            "role__in": [
                User.Role.PENTESTER_SENIOR,
                User.Role.PENTESTER_JUNIOR,
                User.Role.PENTESTER_INTERN,
            ]
        },
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def member_count(self):
        return self.members.count()

    @property
    def leads(self):
        return self.members.filter(squad_memberships__is_lead=True)


class SquadMembership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    squad = models.ForeignKey(
        Squad, on_delete=models.CASCADE, related_name="squad_memberships"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="squad_memberships"
    )
    is_lead = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [["squad", "user"]]
        ordering = ["-is_lead", "joined_at"]

    def __str__(self):
        lead_tag = " (Lead)" if self.is_lead else ""
        return f"{self.user.full_name} in {self.squad.name}{lead_tag}"


class Holiday(models.Model):
    class Country(models.TextChoices):
        UAE = "UAE", "UAE"
        INDIA = "INDIA", "India"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    date = models.DateField()
    country = models.CharField(max_length=10, choices=Country.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        unique_together = [["date", "country"]]

    def __str__(self):
        return f"{self.name} ({self.country}) — {self.date}"
