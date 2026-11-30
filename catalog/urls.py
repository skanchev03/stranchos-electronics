from django.urls import path
from . import views


app_name = 'catalog'

urlpatterns = [
    path('', views.CategoryListView.as_view(), name='category_list'),
    path(
        'compare/',
        views.ProductComparisonView.as_view(),
        name='compare',
    ),
    path(
        'compare/add/<int:pk>/',
        views.AddToComparisonView.as_view(),
        name='compare_add',
    ),
    path(
        'product/<slug:slug>/',
        views.ProductDetailView.as_view(),
        name='product_detail',
    ),
    path(
        'category/<slug:slug>/',
        views.ProductListView.as_view(),
        name='product_list',
    ),
    path(
        'compare/remove/<int:pk>/',
        views.RemoveFromComparisonView.as_view(),
        name='compare_remove',
    ),
    path(
        'compare/clear/',
        views.ClearComparisonView.as_view(),
        name='compare_clear',
    ),
]
