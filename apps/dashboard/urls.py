from django.urls import path
from .views import dashboard_stats, squad_workload, project_timeline, my_assignments, calendar_data

urlpatterns = [
    path("stats/", dashboard_stats, name="dashboard-stats"),
    path("squad-workload/", squad_workload, name="squad-workload"),
    path("project-timeline/", project_timeline, name="project-timeline"),
    path("my-assignments/", my_assignments, name="my-assignments"),
    path("calendar/", calendar_data, name="calendar-data"),
]
