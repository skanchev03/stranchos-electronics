from django.core.cache import cache
from django.db.models import Case, IntegerField, Prefetch, When

from .models import (
    BrandTranslation,
    Product,
    ProductImage,
    ProductTranslation,
)


RECENTLY_VIEWED_LIMIT = 6
RECENTLY_VIEWED_TIMEOUT = 60 * 60 * 24 * 30

RECOMMENDATIONS_LIMIT = 6
RECOMMENDATIONS_TIMEOUT = 60 * 60


def get_translated_products(product_ids, language):
    products = (
        Product.objects
        .filter(
            pk__in=product_ids,
            is_active=True,
            translations__language=language,
        )
        .select_related('brand', 'stock')
        .prefetch_related(
            Prefetch(
                'translations',
                queryset=ProductTranslation.objects.filter(
                    language=language,
                ),
                to_attr='current_translations',
            ),
            Prefetch(
                'brand__translations',
                queryset=BrandTranslation.objects.filter(
                    language=language,
                ),
                to_attr='current_translations',
            ),
            Prefetch(
                'images',
                queryset=ProductImage.objects.order_by(
                    '-is_primary',
                    'display_order',
                    'id',
                ),
            ),
        )
        .distinct()
    )

    products_by_id = {
        product.pk: product
        for product in products
    }

    return [
        products_by_id[product_id]
        for product_id in product_ids
        if product_id in products_by_id
    ]


def get_recently_viewed_products(request, product, language):
    if request.session.session_key is None:
        request.session.create()

    cache_key = (
        f'catalog:recently-viewed:{request.session.session_key}'
    )

    product_ids = cache.get(cache_key, [])

    product_ids = [
        product_id
        for product_id in product_ids
        if product_id != product.pk
    ]

    product_ids.insert(0, product.pk)
    product_ids = product_ids[:RECENTLY_VIEWED_LIMIT]

    cache.set(
        cache_key,
        product_ids,
        timeout=RECENTLY_VIEWED_TIMEOUT,
    )

    recently_viewed_ids = [
        product_id
        for product_id in product_ids
        if product_id != product.pk
    ]

    return get_translated_products(
        recently_viewed_ids,
        language,
    )


def get_recommended_products(product, language):
    cache_key = (
        f'catalog:recommendations:{product.pk}:{language}'
    )

    recommended_ids = cache.get(cache_key)

    if recommended_ids is None:
        category_ids = product.categories.values_list(
            'pk',
            flat=True,
        )

        queryset = (
            Product.objects
            .filter(
                is_active=True,
                categories__in=category_ids,
                translations__language=language,
            )
            .exclude(pk=product.pk)
            .annotate(
                brand_priority=Case(
                    When(
                        brand_id=product.brand_id,
                        then=0,
                    ),
                    default=1,
                    output_field=IntegerField(),
                )
            )
            .order_by(
                'brand_priority',
                '-created_at',
                'pk',
            )
            .distinct()
        )

        recommended_ids = list(
            queryset.values_list('pk', flat=True)[
                :RECOMMENDATIONS_LIMIT
            ]
        )

        cache.set(
            cache_key,
            recommended_ids,
            timeout=RECOMMENDATIONS_TIMEOUT,
        )

    return get_translated_products(
        recommended_ids,
        language,
    )
