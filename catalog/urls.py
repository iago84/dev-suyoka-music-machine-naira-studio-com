from django.urls import path

from .views import ProductDetailView, ProductListView

urlpatterns = [
    path("products", ProductListView.as_view(), name="product_list"),
    path("products/<slug:slug>", ProductDetailView.as_view(), name="product_detail"),
]
