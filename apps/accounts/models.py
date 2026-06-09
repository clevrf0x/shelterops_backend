import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone
from .managers import UserManager


def user_profile_path(instance, filename):
    ext = filename.split(".")[-1]
    return f"profiles/{instance.id}.{ext}"


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        PENTESTER_SENIOR = "PENTESTER_SENIOR", "Senior Resource"
        PENTESTER_JUNIOR = "PENTESTER_JUNIOR", "Junior Resource"
        PENTESTER_INTERN = "PENTESTER_INTERN", "Intern"
        PROJECT_MANAGER = "PROJECT_MANAGER", "Project Manager"
        DEPARTMENT_HEAD = "DEPARTMENT_HEAD", "Department Head"
        C_SUITE = "C_SUITE", "C-Suite"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    role = models.CharField(max_length=50, choices=Role.choices)
    job_position = models.CharField(max_length=150, blank=True)
    profile_photo = models.ImageField(upload_to=user_profile_path, blank=True, null=True)
    location = models.CharField(max_length=100, blank=True)

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_superuser = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(blank=True, null=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name", "role"]

    class Meta:
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def is_pentester(self):
        return self.role in {
            self.Role.PENTESTER_SENIOR,
            self.Role.PENTESTER_JUNIOR,
            self.Role.PENTESTER_INTERN,
        }

    @property
    def is_project_manager(self):
        return self.role == self.Role.PROJECT_MANAGER

    @property
    def is_department_head_or_above(self):
        return self.role in {self.Role.DEPARTMENT_HEAD, self.Role.C_SUITE}

    @property
    def is_c_suite(self):
        return self.role == self.Role.C_SUITE
