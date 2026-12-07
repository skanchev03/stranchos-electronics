from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.db.models import Avg, DecimalField, Prefetch, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect
from django.utils.dateparse import parse_date
from django.utils.translation import get_language
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView
from reviews.models import Review
from wishlist.models import WishlistItem

from .models import (
    Brand,
    BrandTranslation,
    Category,
    CategorySpecification,
    CategoryTranslation,
    Product,
    ProductImage,
    ProductSpecificationValue,
    ProductTranslation,
    SpecificationTranslation
)
from .recommendations import (
    get_recently_viewed_products,
    get_recommended_products,
)


class CategoryListView(ListView):
    model = Category
    template_name = 'catalog/category_list.html'
    context_object_name = 'categories'

    def get_queryset(self):
        language = (get_language() or 'en').split('-')[0]

        translations = CategoryTranslation.objects.filter(
            language=language,
        )

        return (
            Category.objects
            .filter(
                is_active=True,
                parent__isnull=True,
            )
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
        language = (get_language() or 'en').split('-')[0]
        slug = self.kwargs['slug']

        category_translations = CategoryTranslation.objects.filter(
            language=language,
        )

        category_queryset = Category.objects.filter(
            is_active=True,
        ).prefetch_related(
            Prefetch(
                'translations',
                queryset=category_translations,
                to_attr='current_translations',
            )
        )

        self.category = get_object_or_404(
            category_queryset,
            translations__language=language,
            translations__slug=slug,
        )

        self.filter_specifications = self.get_filter_specifications(language)

        product_translations = ProductTranslation.objects.filter(
            language=language,
        )

        brand_translations = BrandTranslation.objects.filter(
            language=language,
        )

        queryset = (
            Product.objects
            .filter(
                is_active=True,
                categories=self.category,
            )
            .select_related('brand', 'stock')
            .prefetch_related(
                Prefetch(
                    'translations',
                    queryset=product_translations,
                    to_attr='current_translations',
                ),
                Prefetch(
                    'brand__translations',
                    queryset=brand_translations,
                    to_attr='current_translations',
                ),
                'images',
            )
            .annotate(
                effective_price=Coalesce(
                    'sale_price',
                    'price',
                    output_field=DecimalField(
                        max_digits=10,
                        decimal_places=2,
                    ),
                )
            )
        )

        search_query = self.request.GET.get('q', '').strip()

        if search_query:
            queryset = queryset.filter(
                Q(
                    translations__language=language,
                    translations__name__icontains=search_query,
                )
                | Q(sku__icontains=search_query)
                | Q(
                    brand__translations__language=language,
                    brand__translations__name__icontains=search_query,
                )
            )

        brand_id = self.request.GET.get('brand', '')

        if brand_id.isdigit():
            queryset = queryset.filter(brand_id=int(brand_id))

        min_price = self.request.GET.get('min_price', '')

        if min_price:
            try:
                min_price_value = Decimal(min_price)

                if min_price_value.is_finite() and min_price_value >= 0:
                    queryset = queryset.filter(
                        effective_price__gte=min_price_value,
                    )
            except InvalidOperation:
                pass

        max_price = self.request.GET.get('max_price', '')

        if max_price:
            try:
                max_price_value = Decimal(max_price)

                if max_price_value.is_finite() and max_price_value >= 0:
                    queryset = queryset.filter(
                        effective_price__lte=max_price_value,
                    )
            except InvalidOperation:
                pass

        for category_specification in self.filter_specifications:
            specification = category_specification.specification
            specification_id = specification.pk
            data_type = specification.data_type

            if data_type == 'text':
                selected_value = self.request.GET.get(
                    f'spec_{specification_id}',
                    '',
                ).strip()

                if selected_value:
                    queryset = queryset.filter(
                        specification_values__specification_id=specification_id,
                        specification_values__value_text=selected_value,
                    )

            elif data_type == 'number':
                minimum = self.request.GET.get(
                    f'spec_{specification_id}_min',
                    '',
                )

                maximum = self.request.GET.get(
                    f'spec_{specification_id}_max',
                    '',
                )

                if minimum:
                    try:
                        minimum_value = Decimal(minimum)

                        if minimum_value.is_finite():
                            queryset = queryset.filter(
                                specification_values__specification_id=specification_id,
                                specification_values__value_number__gte=minimum_value,
                            )
                    except (InvalidOperation, ValueError):
                        pass

                if maximum:
                    try:
                        maximum_value = Decimal(maximum)

                        if maximum_value.is_finite():
                            queryset = queryset.filter(
                                specification_values__specification_id=specification_id,
                                specification_values__value_number__lte=maximum_value,
                            )
                    except (InvalidOperation, ValueError):
                        pass

            elif data_type == 'boolean':
                selected_value = self.request.GET.get(
                    f'spec_{specification_id}',
                    '',
                )

                if selected_value == 'true':
                    queryset = queryset.filter(
                        specification_values__specification_id=specification_id,
                        specification_values__value_boolean=True,
                    )
                elif selected_value == 'false':
                    queryset = queryset.filter(
                        specification_values__specification_id=specification_id,
                        specification_values__value_boolean=False,
                    )

            elif data_type == 'date':
                date_from = self.request.GET.get(
                    f'spec_{specification_id}_from',
                    '',
                )

                date_to = self.request.GET.get(
                    f'spec_{specification_id}_to',
                    '',
                )

                if date_from:
                    parsed_date = parse_date(date_from)

                    if parsed_date:
                        queryset = queryset.filter(
                            specification_values__specification_id=specification_id,
                            specification_values__value_date__gte=parsed_date,
                        )

                if date_to:
                    parsed_date = parse_date(date_to)

                    if parsed_date:
                        queryset = queryset.filter(
                            specification_values__specification_id=specification_id,
                            specification_values__value_date__lte=parsed_date,
                        )

        sort_options = {
            'price_asc': 'effective_price',
            'price_desc': '-effective_price',
            'name': 'translations__name',
            'newest': '-created_at',
        }

        sort = self.request.GET.get('sort', 'newest')

        if sort not in sort_options:
            sort = 'newest'

        queryset = queryset.order_by(
            sort_options[sort],
        ).distinct()

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        language = (get_language() or 'en').split('-')[0]

        brands = Brand.objects.filter(
            is_active=True,
            products__categories=self.category,
            products__is_active=True,
        ).distinct().prefetch_related(
            Prefetch(
                'translations',
                queryset=BrandTranslation.objects.filter(
                    language=language,
                ),
                to_attr='current_translations',
            )
        )

        context['category'] = self.category
        context['brands'] = brands

        context['search_query'] = self.request.GET.get('q', '')
        context['selected_brand'] = self.request.GET.get('brand', '')
        context['min_price'] = self.request.GET.get('min_price', '')
        context['max_price'] = self.request.GET.get('max_price', '')
        context['selected_sort'] = self.request.GET.get('sort', 'newest')

        specification_filters = []

        for category_specification in self.filter_specifications:
            specification = category_specification.specification

            translations = specification.current_translations
            name = translations[0].name if translations else specification.code

            filter_data = {
                'id': specification.pk,
                'name': name,
                'data_type': specification.data_type,
                'unit': specification.unit,
                'selected_value': self.request.GET.get(
                    f'spec_{specification.pk}',
                    '',
                ),
                'selected_min': self.request.GET.get(
                    f'spec_{specification.pk}_min',
                    '',
                ),
                'selected_max': self.request.GET.get(
                    f'spec_{specification.pk}_max',
                    '',
                ),
                'selected_from': self.request.GET.get(
                    f'spec_{specification.pk}_from',
                    '',
                ),
                'selected_to': self.request.GET.get(
                    f'spec_{specification.pk}_to',
                    '',
                ),
            }

            if specification.data_type == 'text':
                filter_data['options'] = (
                    ProductSpecificationValue.objects
                    .filter(
                        product__is_active=True,
                        product__categories=self.category,
                        specification=specification,
                    )
                    .exclude(value_text__isnull=True)
                    .exclude(value_text='')
                    .values_list('value_text', flat=True)
                    .distinct()
                    .order_by('value_text')
                )

            specification_filters.append(filter_data)

        context['specification_filters'] = specification_filters

        return context

    def get_filter_specifications(self, language):
        translations = SpecificationTranslation.objects.filter(
            language=language,
        )

        return list(
            CategorySpecification.objects
            .filter(
                category=self.category,
                is_filterable=True,
            )
            .select_related('specification')
            .prefetch_related(
                Prefetch(
                    'specification__translations',
                    queryset=translations,
                    to_attr='current_translations',
                )
            )
            .order_by('display_order', 'id')
        )


class ProductDetailView(DetailView):
    model = Product
    template_name = 'catalog/product_detail.html'
    context_object_name = 'product'

    def get_queryset(self):
        language = (get_language() or 'en').split('-')[0]

        product_translations = ProductTranslation.objects.filter(
            language=language,
        )

        brand_translations = BrandTranslation.objects.filter(
            language=language,
        )

        specification_translations = SpecificationTranslation.objects.filter(
            language=language,
        )

        specification_values = (
            ProductSpecificationValue.objects
            .select_related('specification')
            .prefetch_related(
                Prefetch(
                    'specification__translations',
                    queryset=specification_translations,
                    to_attr='current_translations',
                )
            )
        )

        images = ProductImage.objects.order_by(
            '-is_primary',
            'display_order',
            'id',
        )

        return (
            Product.objects
            .filter(is_active=True)
            .select_related('brand', 'stock')
            .prefetch_related(
                Prefetch(
                    'translations',
                    queryset=product_translations,
                    to_attr='current_translations',
                ),
                Prefetch(
                    'brand__translations',
                    queryset=brand_translations,
                    to_attr='current_translations',
                ),
                Prefetch(
                    'images',
                    queryset=images,
                ),
                Prefetch(
                    'specification_values',
                    queryset=specification_values,
                ),
            )
        )

    def get_object(self, queryset=None):
        language = (get_language() or 'en').split('-')[0]

        if queryset is None:
            queryset = self.get_queryset()

        return get_object_or_404(
            queryset,
            translations__language=language,
            translations__slug=self.kwargs['slug'],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        language = (get_language() or 'en').split('-')[0]

        context['product_translation'] = (
            self.object.current_translations[0]
            if self.object.current_translations
            else None
        )

        context['stock'] = getattr(self.object, 'stock', None)

        context['in_wishlist'] = False

        if self.request.user.is_authenticated:
            context['in_wishlist'] = WishlistItem.objects.filter(
                wishlist__user=self.request.user,
                product=self.object,
            ).exists()

        reviews = self.object.reviews.select_related(
            'user',
        ).all()

        context['reviews'] = reviews
        context['review_count'] = reviews.count()
        context['average_rating'] = reviews.aggregate(
            average=Avg('rating'),
        )['average']

        context['user_review'] = None

        if self.request.user.is_authenticated:
            context['user_review'] = reviews.filter(
                user=self.request.user,
            ).first()

        context['recently_viewed_products'] = (
            get_recently_viewed_products(
                self.request,
                self.object,
                language,
            )
        )

        context['recommended_products'] = (
            get_recommended_products(
                self.object,
                language,
            )
        )

        return context


class AddToComparisonView(View):
    def post(self, request, pk):
        product = get_object_or_404(
            Product,
            pk=pk,
            is_active=True,
        )

        comparison_products = request.session.get(
            'comparison_products',
            [],
        )

        product_id = str(product.pk)

        if product_id in comparison_products:
            messages.info(
                request,
                'This product is already in your comparison.',
            )
        elif len(comparison_products) >= 2:
            messages.warning(
                request,
                'You can compare a maximum of two products. '
                'Remove one before adding another.',
            )
        else:
            comparison_products.append(product_id)

            request.session['comparison_products'] = (
                comparison_products
            )

            messages.success(
                request,
                'Product added to comparison.',
            )

        return redirect('catalog:compare')


class ProductComparisonView(TemplateView):
    template_name = 'catalog/product_comparison.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        language = (get_language() or 'en').split('-')[0]

        selected_ids = self.request.session.get(
            'comparison_products',
            [],
        )

        product_translations = ProductTranslation.objects.filter(
            language=language,
        )

        brand_translations = BrandTranslation.objects.filter(
            language=language,
        )

        specification_translations = SpecificationTranslation.objects.filter(
            language=language,
        )

        specification_values = (
            ProductSpecificationValue.objects
            .select_related('specification')
            .prefetch_related(
                Prefetch(
                    'specification__translations',
                    queryset=specification_translations,
                    to_attr='current_translations',
                )
            )
        )

        products_queryset = (
            Product.objects
            .filter(
                pk__in=selected_ids,
                is_active=True,
            )
            .select_related('brand', 'stock')
            .prefetch_related(
                Prefetch(
                    'translations',
                    queryset=product_translations,
                    to_attr='current_translations',
                ),
                Prefetch(
                    'brand__translations',
                    queryset=brand_translations,
                    to_attr='current_translations',
                ),
                Prefetch(
                    'specification_values',
                    queryset=specification_values,
                ),
            )
        )

        products_by_id = {
            str(product.pk): product
            for product in products_queryset
        }

        products = [
            products_by_id[product_id]
            for product_id in selected_ids
            if product_id in products_by_id
        ]

        specifications = {}

        for product in products:
            for item in product.specification_values.all():
                specification = item.specification

                translations = specification.current_translations

                specification_name = (
                    translations[0].name
                    if translations
                    else specification.code
                )

                if specification.pk not in specifications:
                    specifications[specification.pk] = {
                        'name': specification_name,
                        'values': {},
                    }

                if specification.data_type == 'text':
                    value = item.value_text

                elif specification.data_type == 'number':
                    value = item.value_number

                    if value is not None and specification.unit:
                        value = f'{value} {specification.unit}'

                elif specification.data_type == 'boolean':
                    value = (
                        'Yes' if item.value_boolean else 'No'
                    )

                elif specification.data_type == 'date':
                    value = item.value_date

                else:
                    value = None

                specifications[specification.pk]['values'][
                    product.pk
                ] = value

        comparison_rows = []

        for specification in specifications.values():
            comparison_rows.append({
                'name': specification['name'],
                'values': [
                    specification['values'].get(product.pk)
                    for product in products
                ],
            })

        context['products'] = products
        context['comparison_rows'] = comparison_rows

        return context


class RemoveFromComparisonView(View):
    def post(self, request, pk):
        comparison_products = request.session.get(
            'comparison_products',
            [],
        )

        product_id = str(pk)

        if product_id in comparison_products:
            comparison_products.remove(product_id)

            request.session['comparison_products'] = (
                comparison_products
            )

            messages.success(
                request,
                'Product removed from comparison.',
            )

        return redirect('catalog:compare')


class ClearComparisonView(View):
    def post(self, request):
        request.session['comparison_products'] = []

        messages.success(
            request,
            'Comparison cleared.',
        )

        return redirect('catalog:compare')
