from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import get_language
from django.views.generic import CreateView, UpdateView, DeleteView

from catalog.models import Product
from .forms import ReviewForm
from .models import Review


class ReviewMixin:
    def get_product_translation(self, product):
        language = (get_language() or 'en').split('-')[0]

        translation = product.translations.filter(
            language=language,
        ).first()

        if translation is None:
            translation = product.translations.first()

        return translation

    def get_product_url(self, product):
        translation = self.get_product_translation(product)

        if translation is None:
            return reverse('catalog:category_list')

        return reverse(
            'catalog:product_detail',
            kwargs={'slug': translation.slug},
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        product = getattr(self, 'product', None)

        if product is None and self.object:
            product = self.object.product

        context['product'] = product
        context['product_translation'] = (
            self.get_product_translation(product)
            if product else None
        )

        return context



class ReviewCreateView(LoginRequiredMixin, ReviewMixin, CreateView):
    model = Review
    form_class = ReviewForm
    template_name = 'reviews/review_form.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        self.product = get_object_or_404(
            Product,
            pk=kwargs['product_id'],
            is_active=True,
        )

        existing_review = Review.objects.filter(
            user=request.user,
            product=self.product,
        ).first()

        if existing_review:
            messages.info(
                request,
                'You have already reviewed this product. '
                'You can edit your existing review.',
            )
            return redirect(
                'reviews:edit',
                pk=existing_review.pk,
            )

        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.user = self.request.user
        form.instance.product = self.product

        messages.success(
            self.request,
            'Your review has been submitted.',
        )

        return super().form_valid(form)

    def get_success_url(self):
        return self.get_product_url(self.product)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['product'] = self.product
        return context


class ReviewUpdateView(LoginRequiredMixin, ReviewMixin, UpdateView):
    model = Review
    form_class = ReviewForm
    template_name = 'reviews/review_form.html'

    def get_queryset(self):
        return Review.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(
            self.request,
            'Your review has been updated.',
        )
        return super().form_valid(form)

    def get_success_url(self):
        return self.get_product_url(self.object.product)


class ReviewDeleteView(LoginRequiredMixin, ReviewMixin, DeleteView):
    model = Review
    template_name = 'reviews/review_confirm_delete.html'

    def get_queryset(self):
        return Review.objects.filter(user=self.request.user)

    def form_valid(self, form):
        product = self.object.product

        messages.success(
            self.request,
            'Your review has been deleted.',
        )

        self.object.delete()

        return redirect(self.get_product_url(product))
