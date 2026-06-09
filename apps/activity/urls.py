from django.urls import path
from .views import (
    ActivityLogListView,
    AttachmentUploadView,
    CommentListCreateView,
    CommentDetailView,
    NotificationListView,
    unread_notification_count,
    mark_notification_read,
    mark_all_notifications_read,
)

urlpatterns = [
    path("", ActivityLogListView.as_view(), name="activity-list"),
    path("attachments/", AttachmentUploadView.as_view(), name="attachment-upload"),
    path("comments/", CommentListCreateView.as_view(), name="comment-list"),
    path("comments/<uuid:pk>/", CommentDetailView.as_view(), name="comment-detail"),
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path("notifications/unread-count/", unread_notification_count, name="notification-unread-count"),
    path("notifications/<uuid:pk>/read/", mark_notification_read, name="notification-read"),
    path("notifications/read-all/", mark_all_notifications_read, name="notification-read-all"),
]
