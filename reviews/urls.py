from django.urls import path

from . import views

app_name = 'reviews'

urlpatterns = [
    path(
        'add/<int:product_id>/',
        views.ReviewCreateView.as_view(),
        name='add',
    ),
    path(
        '<int:pk>/edit/',
        views.ReviewUpdateView.as_view(),
        name='edit',
    ),
    path(
        '<int:pk>/delete/',
        views.ReviewDeleteView.as_view(),
        name='delete',
    ),
]
