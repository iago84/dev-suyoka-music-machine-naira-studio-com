from django.urls import path

from .views import ReleaseFeedView, ReleaseLatestView

urlpatterns = [
    path("releases/latest", ReleaseLatestView.as_view(), name="release_latest"),
    path("releases/<slug:product>/<str:channel>.json", ReleaseFeedView.as_view(), name="release_feed"),
]
