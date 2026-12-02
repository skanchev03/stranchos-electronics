from decimal import Decimal

from django.test import RequestFactory, TestCase
from django.contrib.sessions.middleware import SessionMiddleware

from catalog.models import Brand, Product
from inventory.models import Stock

from .cart import Cart


class CartTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()

        self.request = self.factory.get('/')
        middleware = SessionMiddleware(lambda request: None)
        middleware.process_request(self.request)
        self.request.session.save()

        self.cart = Cart(self.request)

        self.brand = Brand.objects.create()

        self.product = Product.objects.create(
            sku='TEST-001',
            brand=self.brand,
            price=Decimal('100.00'),
        )

        self.stock = Stock.objects.create(
            product=self.product,
            quantity=10,
        )

    def test_cart_starts_empty(self):
        self.assertEqual(len(self.cart), 0)
        self.assertEqual(self.cart.get_total_price(), Decimal('0.00'))

    def test_add_product(self):
        self.cart.add(self.product)

        self.assertEqual(len(self.cart), 1)
        self.assertEqual(
            self.cart.cart[str(self.product.pk)]['quantity'],
            1,
        )

    def test_add_product_increases_quantity(self):
        self.cart.add(self.product, quantity=2)
        self.cart.add(self.product, quantity=3)

        self.assertEqual(len(self.cart), 5)

    def test_update_product_quantity(self):
        self.cart.add(self.product, quantity=2)
        self.cart.update(self.product, quantity=5)

        self.assertEqual(len(self.cart), 5)

    def test_add_rejects_insufficient_stock(self):
        with self.assertRaises(ValueError):
            self.cart.add(self.product, quantity=11)

        self.assertEqual(len(self.cart), 0)

    def test_add_rejects_inactive_product(self):
        self.product.is_active = False
        self.product.save()

        with self.assertRaises(ValueError):
            self.cart.add(self.product)

    def test_add_rejects_product_without_stock_record(self):
        self.stock.delete()

        with self.assertRaises(ValueError):
            self.cart.add(self.product)

    def test_remove_product(self):
        self.cart.add(self.product)
        self.cart.remove(self.product)

        self.assertEqual(len(self.cart), 0)

    def test_clear_cart(self):
        self.cart.add(self.product)
        self.cart.clear()

        self.assertEqual(len(self.cart), 0)
        self.assertEqual(self.request.session['cart'], {})

    def test_cart_can_be_reused_after_clearing(self):
        self.cart.add(self.product)
        self.cart.clear()
        self.cart.add(self.product)

        self.assertEqual(len(self.cart), 1)

    def test_regular_price_calculation(self):
        self.cart.add(self.product, quantity=2)

        self.assertEqual(
            self.cart.get_total_price(),
            Decimal('200.00'),
        )

    def test_sale_price_calculation(self):
        self.product.sale_price = Decimal('80.00')
        self.product.save()

        self.cart.add(self.product, quantity=2)

        self.assertEqual(
            self.cart.get_total_price(),
            Decimal('160.00'),
        )

    def test_cart_iteration_includes_product_details(self):
        self.cart.add(self.product, quantity=2)

        items = list(self.cart)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['product'], self.product)
        self.assertEqual(items[0]['quantity'], 2)
        self.assertEqual(items[0]['price'], Decimal('100.00'))
        self.assertEqual(items[0]['total_price'], Decimal('200.00'))

    def test_cart_length_counts_total_quantity(self):
        self.cart.add(self.product, quantity=4)

        self.assertEqual(len(self.cart), 4)

    def test_stock_reduction_flags_cart_item(self):
        self.cart.add(self.product, quantity=5)

        self.stock.quantity = 3
        self.stock.save()

        item = list(self.cart)[0]

        self.assertEqual(item['available_quantity'], 3)
        self.assertFalse(item['is_available'])
        self.assertTrue(self.cart.has_stock_issues)

    def test_stock_reduction_with_sufficient_quantity(self):
        self.cart.add(self.product, quantity=5)

        self.stock.quantity = 7
        self.stock.save()

        item = list(self.cart)[0]

        self.assertEqual(item['available_quantity'], 7)
        self.assertTrue(item['is_available'])
        self.assertFalse(self.cart.has_stock_issues)

    def test_missing_stock_record_flags_cart_item(self):
        self.cart.add(self.product, quantity=1)

        self.stock.delete()

        item = list(self.cart)[0]

        self.assertEqual(item['available_quantity'], 0)
        self.assertFalse(item['is_available'])
        self.assertTrue(self.cart.has_stock_issues)

    def test_inactive_product_is_not_displayed(self):
        self.cart.add(self.product)

        self.product.is_active = False
        self.product.save()

        self.assertEqual(list(self.cart), [])

    def test_deleted_product_is_not_displayed(self):
        self.cart.add(self.product)

        self.product.delete()

        self.assertEqual(list(self.cart), [])

    def test_inactive_product_is_removed_from_session(self):
        self.cart.add(self.product)

        self.product.is_active = False
        self.product.save()

        list(self.cart)

        self.assertNotIn(
            str(self.product.pk),
            self.request.session['cart'],
        )

    def test_deleted_product_is_removed_from_session(self):
        self.cart.add(self.product)
        product_id = str(self.product.pk)

        self.product.delete()

        list(self.cart)

        self.assertNotIn(
            product_id,
            self.request.session['cart'],
        )

    def test_cart_length_excludes_inactive_products(self):
        self.cart.add(self.product, quantity=3)

        self.product.is_active = False
        self.product.save()

        self.assertEqual(len(self.cart), 0)
        self.assertEqual(self.request.session['cart'], {})
