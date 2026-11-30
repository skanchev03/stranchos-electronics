from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from catalog.models import (
    Brand,
    BrandTranslation,
    Category,
    CategorySpecification,
    CategoryTranslation,
    Product,
    ProductSpecificationValue,
    ProductTranslation,
    Specification,
    SpecificationTranslation,
)
from inventory.models import Stock


class CatalogTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Category
        cls.category = Category.objects.create()

        CategoryTranslation.objects.create(
            category=cls.category,
            language='en',
            name='Gaming PCs',
            slug='gaming-pcs',
            description='Gaming desktop computers.',
        )

        # Brand
        cls.brand = Brand.objects.create()

        BrandTranslation.objects.create(
            brand=cls.brand,
            language='en',
            name='ASUS',
            slug='asus',
        )

        # Second brand
        cls.second_brand = Brand.objects.create()

        BrandTranslation.objects.create(
            brand=cls.second_brand,
            language='en',
            name='MSI',
            slug='msi',
        )

        # Products
        cls.product_1 = cls.create_product(
            sku='ASUS-001',
            name='ASUS Gaming PC',
            slug='asus-gaming-pc',
            price='1500.00',
            brand=cls.brand,
        )

        cls.product_2 = cls.create_product(
            sku='ASUS-002',
            name='ASUS Gaming PC Pro',
            slug='asus-gaming-pc-pro',
            price='2000.00',
            brand=cls.brand,
        )

        cls.product_3 = cls.create_product(
            sku='MSI-001',
            name='MSI Gaming PC',
            slug='msi-gaming-pc',
            price='1800.00',
            brand=cls.second_brand,
        )

        # Specifications
        cls.processor = cls.create_specification(
            code='processor',
            name='Processor',
            data_type='text',
        )

        cls.ram = cls.create_specification(
            code='ram-capacity',
            name='RAM Capacity',
            data_type='number',
            unit='GB',
        )

        cls.bluetooth = cls.create_specification(
            code='bluetooth',
            name='Bluetooth',
            data_type='boolean',
        )

        # Enable filtering for these specifications in Gaming PCs.
        for specification in (
            cls.processor,
            cls.ram,
            cls.bluetooth,
        ):
            CategorySpecification.objects.create(
                category=cls.category,
                specification=specification,
                is_filterable=True,
            )

        # Product specification values.
        cls.add_specification(
            cls.product_1,
            cls.processor,
            value_text='AMD Ryzen 5',
        )
        cls.add_specification(
            cls.product_1,
            cls.ram,
            value_number=Decimal('16'),
        )
        cls.add_specification(
            cls.product_1,
            cls.bluetooth,
            value_boolean=True,
        )

        cls.add_specification(
            cls.product_2,
            cls.processor,
            value_text='AMD Ryzen 7',
        )
        cls.add_specification(
            cls.product_2,
            cls.ram,
            value_number=Decimal('32'),
        )
        cls.add_specification(
            cls.product_2,
            cls.bluetooth,
            value_boolean=False,
        )

        cls.add_specification(
            cls.product_3,
            cls.processor,
            value_text='AMD Ryzen 5',
        )
        cls.add_specification(
            cls.product_3,
            cls.ram,
            value_number=Decimal('64'),
        )
        cls.add_specification(
            cls.product_3,
            cls.bluetooth,
            value_boolean=True,
        )

    @classmethod
    def create_product(cls, sku, name, slug, price, brand):
        product = Product.objects.create(
            sku=sku,
            brand=brand,
            price=Decimal(price),
        )

        product.categories.add(cls.category)

        ProductTranslation.objects.create(
            product=product,
            language='en',
            name=name,
            slug=slug,
            description=f'{name} description.',
        )

        Stock.objects.create(
            product=product,
            quantity=10,
        )

        return product

    @classmethod
    def create_specification(cls, code, name, data_type, unit=''):
        specification = Specification.objects.create(
            code=code,
            data_type=data_type,
            unit=unit,
        )

        SpecificationTranslation.objects.create(
            specification=specification,
            language='en',
            name=name,
        )

        return specification

    @classmethod
    def add_specification(
        cls,
        product,
        specification,
        value_text=None,
        value_number=None,
        value_boolean=None,
        value_date=None,
    ):
        return ProductSpecificationValue.objects.create(
            product=product,
            specification=specification,
            value_text=value_text,
            value_number=value_number,
            value_boolean=value_boolean,
            value_date=value_date,
        )


class ProductListingTests(CatalogTestBase):

    def setUp(self):
        self.url = reverse(
            'catalog:product_list',
            kwargs={'slug': 'gaming-pcs'},
        )

    def get_product_skus(self, response):
        return {
            product.sku
            for product in response.context['products']
        }

    def test_product_list_returns_category_products(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-001', 'ASUS-002', 'MSI-001'},
        )

    def test_search_by_product_name(self):
        response = self.client.get(
            self.url,
            {'q': 'ASUS Gaming PC Pro'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-002'},
        )

    def test_search_by_sku(self):
        response = self.client.get(
            self.url,
            {'q': 'MSI-001'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'MSI-001'},
        )

    def test_search_by_brand(self):
        response = self.client.get(
            self.url,
            {'q': 'MSI'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'MSI-001'},
        )

    def test_filter_by_brand(self):
        response = self.client.get(
            self.url,
            {'brand': str(self.brand.pk)},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-001', 'ASUS-002'},
        )

    def test_filter_by_minimum_price(self):
        response = self.client.get(
            self.url,
            {'min_price': '1800'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-002', 'MSI-001'},
        )

    def test_filter_by_maximum_price(self):
        response = self.client.get(
            self.url,
            {'max_price': '1800'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-001', 'MSI-001'},
        )

    def test_filter_by_text_specification(self):
        response = self.client.get(
            self.url,
            {f'spec_{self.processor.pk}': 'AMD Ryzen 5'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-001', 'MSI-001'},
        )

    def test_filter_by_minimum_and_maximum_number(self):
        response = self.client.get(
            self.url,
            {
                f'spec_{self.ram.pk}_min': '32',
                f'spec_{self.ram.pk}_max': '64',
            },
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-002', 'MSI-001'},
        )

    def test_filter_by_boolean_true(self):
        response = self.client.get(
            self.url,
            {f'spec_{self.bluetooth.pk}': 'true'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-001', 'MSI-001'},
        )

    def test_filter_by_boolean_false(self):
        response = self.client.get(
            self.url,
            {f'spec_{self.bluetooth.pk}': 'false'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-002'},
        )

    def test_combine_brand_and_specification_filters(self):
        response = self.client.get(
            self.url,
            {
                'brand': str(self.brand.pk),
                f'spec_{self.ram.pk}_min': '32',
            },
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-002'},
        )

    def test_invalid_numeric_filter_is_ignored(self):
        response = self.client.get(
            self.url,
            {f'spec_{self.ram.pk}_min': 'not-a-number'},
        )

        self.assertEqual(
            self.get_product_skus(response),
            {'ASUS-001', 'ASUS-002', 'MSI-001'},
        )

    def test_no_matching_products(self):
        response = self.client.get(
            self.url,
            {'q': 'This product does not exist'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.context['products']),
            0,
        )

    def test_sort_by_price_ascending(self):
        response = self.client.get(
            self.url,
            {'sort': 'price_asc'},
        )

        products = list(response.context['products'])

        self.assertEqual(
            [product.sku for product in products],
            ['ASUS-001', 'MSI-001', 'ASUS-002'],
        )

    def test_sort_by_price_descending(self):
        response = self.client.get(
            self.url,
            {'sort': 'price_desc'},
        )

        products = list(response.context['products'])

        self.assertEqual(
            [product.sku for product in products],
            ['ASUS-002', 'MSI-001', 'ASUS-001'],
        )


class ProductComparisonTests(CatalogTestBase):

    def setUp(self):
        self.compare_url = reverse('catalog:compare')
        self.add_url = reverse(
            'catalog:compare_add',
            kwargs={'pk': self.product_1.pk},
        )

    def test_add_product_to_comparison(self):
        response = self.client.post(self.add_url)

        self.assertRedirects(response, self.compare_url)
        self.assertEqual(
            self.client.session['comparison_products'],
            [str(self.product_1.pk)],
        )

    def test_prevent_duplicate_products(self):
        self.client.post(self.add_url)
        self.client.post(self.add_url)

        self.assertEqual(
            self.client.session['comparison_products'],
            [str(self.product_1.pk)],
        )

    def test_comparison_allows_two_products(self):
        self.client.post(self.add_url)

        second_url = reverse(
            'catalog:compare_add',
            kwargs={'pk': self.product_2.pk},
        )
        self.client.post(second_url)

        self.assertEqual(
            self.client.session['comparison_products'],
            [
                str(self.product_1.pk),
                str(self.product_2.pk),
            ],
        )

    def test_comparison_rejects_third_product(self):
        self.client.post(self.add_url)

        self.client.post(
            reverse(
                'catalog:compare_add',
                kwargs={'pk': self.product_2.pk},
            )
        )

        self.client.post(
            reverse(
                'catalog:compare_add',
                kwargs={'pk': self.product_3.pk},
            )
        )

        self.assertEqual(
            len(self.client.session['comparison_products']),
            2,
        )

    def test_remove_product_from_comparison(self):
        self.client.post(self.add_url)

        remove_url = reverse(
            'catalog:compare_remove',
            kwargs={'pk': self.product_1.pk},
        )

        response = self.client.post(remove_url)

        self.assertRedirects(response, self.compare_url)
        self.assertEqual(
            self.client.session['comparison_products'],
            [],
        )

    def test_clear_comparison(self):
        self.client.post(self.add_url)

        self.client.post(
            reverse(
                'catalog:compare_add',
                kwargs={'pk': self.product_2.pk},
            )
        )

        response = self.client.post(
            reverse('catalog:compare_clear')
        )

        self.assertRedirects(response, self.compare_url)
        self.assertEqual(
            self.client.session['comparison_products'],
            [],
        )

    def test_comparison_page_displays_selected_products(self):
        self.client.post(self.add_url)

        self.client.post(
            reverse(
                'catalog:compare_add',
                kwargs={'pk': self.product_2.pk},
            )
        )

        response = self.client.get(self.compare_url)

        self.assertEqual(response.status_code, 200)

        displayed_products = response.context['products']

        self.assertEqual(len(displayed_products), 2)
        self.assertEqual(
            {product.pk for product in displayed_products},
            {self.product_1.pk, self.product_2.pk},
        )


class ProductDetailTests(CatalogTestBase):

    def test_product_detail_page_loads(self):
        url = reverse(
            'catalog:product_detail',
            kwargs={'slug': 'asus-gaming-pc'},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context['product'],
            self.product_1,
        )

    def test_product_detail_displays_product_translation(self):
        url = reverse(
            'catalog:product_detail',
            kwargs={'slug': 'asus-gaming-pc'},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.context['product_translation'].name,
            'ASUS Gaming PC',
        )

    def test_inactive_product_detail_returns_404(self):
        self.product_1.is_active = False
        self.product_1.save()

        url = reverse(
            'catalog:product_detail',
            kwargs={'slug': 'asus-gaming-pc'},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_nonexistent_product_detail_returns_404(self):
        url = reverse(
            'catalog:product_detail',
            kwargs={'slug': 'does-not-exist'},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)
