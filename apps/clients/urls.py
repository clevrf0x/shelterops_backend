from django.urls import path
from .views import ClientListCreateView, ClientDetailView, client_industries

urlpatterns = [
    path("", ClientListCreateView.as_view(), name="client-list"),
    path("industries/", client_industries, name="client-industries"),
    path("<uuid:pk>/", ClientDetailView.as_view(), name="client-detail"),
]
