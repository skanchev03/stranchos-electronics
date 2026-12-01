from django.urls import path

from . import views

app_name = 'wishlist'

urlpatterns = [
    path('', views.WishlistView.as_view(), name='detail'),
    path(
        'add/<int:product_id>/',
        views.AddToWishlistView.as_view(),
        name='add',
    ),
    path(
        'remove/<int:product_id>/',
        views.RemoveFromWishlistView.as_view(),
        name='remove',
    ),
]
