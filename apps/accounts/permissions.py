from rest_framework import permissions

from .models import User


class IsProjectManager(permissions.BasePermission):
    """Allows Project Managers, Department Heads, and C-Suite."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return (
            request.user.is_project_manager
            or request.user.is_department_head_or_above
        )


class IsDepartmentHeadOrAbove(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_department_head_or_above
        )


class IsCsuite(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_c_suite
        )


class IsPentester(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_pentester
        )


class IsAdminOrPentesterOrReadOnly(permissions.BasePermission):
    """
    Allow read access to all authenticated users.
    Allow write access only to Admin (C-Suite, Department Head) and Pentester roles.
    Project Managers get view-only access.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return (
            request.user.role
            in [
                User.Role.C_SUITE,
                User.Role.DEPARTMENT_HEAD,
                User.Role.PENTESTER_SENIOR,
                User.Role.PENTESTER_JUNIOR,
                User.Role.PENTESTER_INTERN,
            ]
            or request.user.role.startswith("PENTESTER")
        )


class IsAdminOrPentesterOrPMOrReadOnly(permissions.BasePermission):
    """
    Allow read access to all authenticated users.
    Allow write access to Admin (C-Suite, Department Head), Pentester, and Project Manager roles.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return (
            request.user.role
            in [
                User.Role.C_SUITE,
                User.Role.DEPARTMENT_HEAD,
                User.Role.PROJECT_MANAGER,
                User.Role.PENTESTER_SENIOR,
                User.Role.PENTESTER_JUNIOR,
                User.Role.PENTESTER_INTERN,
            ]
            or request.user.role.startswith("PENTESTER")
        )
