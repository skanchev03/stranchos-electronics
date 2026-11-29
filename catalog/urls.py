from django.urls import path
from . import views

app_name = 'catalog'

urlpatterns = [
    path('', views.CategoryListView.as_view(), name='category_list'),
    path(
        'category/<slug:slug>/',
        views.ProductListView.as_view(),
        name='product_list',
    ),
]
