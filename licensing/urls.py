from django.urls import path

from .views import (
    ActivateView,
    BackerRedeemView,
    DeactivateView,
    PublicKeyView,
    RefreshView,
    ValidateView,
)

urlpatterns = [
    path("public-key", PublicKeyView.as_view(), name="public_key"),
    path("activate", ActivateView.as_view(), name="activate"),
    path("validate", ValidateView.as_view(), name="validate"),
    path("deactivate", DeactivateView.as_view(), name="deactivate"),
    path("refresh", RefreshView.as_view(), name="refresh"),
    path("backers/redeem", BackerRedeemView.as_view(), name="backer_redeem"),
]
