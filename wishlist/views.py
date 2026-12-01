from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import get_language
from django.views import View
from django.views.generic import TemplateView

from catalog.models import Product, ProductTranslation, BrandTranslation

from .models import Wishlist, WishlistItem


class WishlistView(LoginRequiredMixin, TemplateView):
    template_name = 'wishlist/wishlist.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        wishlist, _ = Wishlist.objects.get_or_create(
            user=self.request.user
        )

        context['wishlist'] = wishlist

        language = (get_language() or 'en').split('-')[0]

        product_translations = ProductTranslation.objects.filter(
            language=language,
        )

        brand_translations = BrandTranslation.objects.filter(
            language=language,
        )

        context['items'] = (
            wishlist.items
            .select_related(
                'product',
                'product__brand',
                'product__stock',
            )
            .prefetch_related(
                Prefetch(
                    'product__translations',
                    queryset=product_translations,
                    to_attr='current_translations',
                ),
                Prefetch(
                    'product__brand__translations',
                    queryset=brand_translations,
                    to_attr='current_translations',
                ),
                'product__images',
            )
        )

        return context


class AddToWishlistView(LoginRequiredMixin, View):
    def post(self, request, product_id):
        product = get_object_or_404(
            Product,
            pk=product_id,
            is_active=True,
        )

        wishlist, _ = Wishlist.objects.get_or_create(
            user=request.user
        )

        _, created = WishlistItem.objects.get_or_create(
            wishlist=wishlist,
            product=product,
        )

        if created:
            messages.success(
                request,
                'Product added to your wishlist.',
            )
        else:
            messages.info(
                request,
                'This product is already in your wishlist.',
            )

        return redirect('wishlist:detail')


class RemoveFromWishlistView(LoginRequiredMixin, View):
    def post(self, request, product_id):
        wishlist = get_object_or_404(
            Wishlist,
            user=request.user,
        )

        item = get_object_or_404(
            WishlistItem,
            wishlist=wishlist,
            product_id=product_id,
        )

        item.delete()

        messages.success(
            request,
            'Product removed from your wishlist.',
        )

        return redirect('wishlist:detail')
