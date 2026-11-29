from django.db.models import Prefetch
from django.shortcuts import render
from django.utils.translation import get_language
from django.views.generic import ListView

from .models import Category, CategoryTranslation, Product, ProductTranslation


class CategoryListView(ListView):
    model = Category
    template_name = 'catalog/category_list.html'
    context_object_name = 'categories'

    def get_queryset(self):
        language = get_language() or 'en'

        translations = CategoryTranslation.objects.filter(
            language=language,
        )

        return (
            Category.objects
            .filter(is_active=True, parent__isnull=True)
            .prefetch_related(
                Prefetch(
                    'translations',
                    queryset=translations,
                    to_attr='current_translations',
                )
            )
        )


class ProductListView(ListView):
    model = Product
    template_name = 'catalog/product_list.html'
    context_object_name = 'products'
    paginate_by = 12

    def get_queryset(self):
        language = get_language() or 'en'
        slug = self.kwargs['slug']

        category = Category.objects.filter(
            is_active=True,
            translations__language=language,
            translations__slug=slug,
        ).first()

        if category is None:
            return Product.objects.none()

        self.category = category

        translations = ProductTranslation.objects.filter(
            language=language,
        )

        return (
            Product.objects
            .filter(
                is_active=True,
                categories=category,
            )
            .select_related('brand')
            .prefetch_related(
                Prefetch(
                    'translations',
                    queryset=translations,
                    to_attr='current_translations',
                ),
                'images',
            )
            .distinct()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['category'] = getattr(self, 'category', None)
        return context
