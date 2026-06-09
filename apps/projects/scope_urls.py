from django.urls import path
from .views import (
    ScopeListCreateView, ScopeDetailView, assign_scope,
    change_scope_status, change_scope_date,
    calculate_scope_end_date, check_squad_overlap,
    scope_status_logs, scope_date_change_logs,
)

urlpatterns = [
    path("", ScopeListCreateView.as_view(), name="scope-list"),
    path("<uuid:pk>/", ScopeDetailView.as_view(), name="scope-detail"),
    path("<uuid:pk>/assign/", assign_scope, name="scope-assign"),
    path("<uuid:pk>/status/", change_scope_status, name="scope-status"),
    path("<uuid:pk>/dates/", change_scope_date, name="scope-dates"),
    path("<uuid:pk>/status-logs/", scope_status_logs, name="scope-status-logs"),
    path("<uuid:pk>/date-logs/", scope_date_change_logs, name="scope-date-logs"),
    path("calculate-end-date/", calculate_scope_end_date, name="scope-calculate-end-date"),
    path("check-squad-overlap/", check_squad_overlap, name="scope-check-squad-overlap"),
]
