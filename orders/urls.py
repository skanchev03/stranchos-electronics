from django.urls import path

from . import views


app_name = 'orders'

urlpatterns = [
    path('', views.OrderListView.as_view(), name='list'),
    path('<int:pk>/', views.OrderDetailView.as_view(), name='detail'),
    path(
        '<int:pk>/cancel/',
        views.OrderCancelView.as_view(),
        name='cancel',
    ),
]
