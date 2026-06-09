from django.urls import path
from .views import (
    SquadListCreateView, SquadDetailView, add_squad_member, remove_squad_member,
    HolidayListCreateView, HolidayDetailView,
)

urlpatterns = [
    path("", SquadListCreateView.as_view(), name="squad-list"),
    path("<uuid:pk>/", SquadDetailView.as_view(), name="squad-detail"),
    path("<uuid:pk>/members/", add_squad_member, name="squad-add-member"),
    path("<uuid:pk>/members/remove/", remove_squad_member, name="squad-remove-member"),
    path("holidays/", HolidayListCreateView.as_view(), name="holiday-list"),
    path("holidays/<uuid:pk>/", HolidayDetailView.as_view(), name="holiday-detail"),
]
