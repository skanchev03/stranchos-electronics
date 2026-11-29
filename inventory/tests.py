from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from catalog.models import Brand, Product
from .models import Stock, StockMovement


User = get_user_model()


class StockModelTests(TestCase):

    def setUp(self):
        self.brand = Brand.objects.create()
        self.product = Product.objects.create(
            sku='TEST-001',
            brand=self.brand,
            price=100,
        )

    def test_available_quantity(self):
        stock = Stock.objects.create(
            product=self.product,
            quantity=20,
            reserved_quantity=3,
        )

        self.assertEqual(stock.available_quantity, 17)

    def test_default_values(self):
        stock = Stock.objects.create(product=self.product)

        self.assertEqual(stock.quantity, 0)
        self.assertEqual(stock.reserved_quantity, 0)
        self.assertEqual(stock.reorder_threshold, 5)

    def test_one_stock_record_per_product(self):
        Stock.objects.create(product=self.product)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Stock.objects.create(product=self.product)


class StockMovementTests(TestCase):

    def setUp(self):
        self.brand = Brand.objects.create()
        self.product = Product.objects.create(
            sku='TEST-002',
            brand=self.brand,
            price=100,
        )
        self.user = User.objects.create_user(
            username='stockadmin',
            password='test-password-123',
        )

    def test_create_stock_movement(self):
        movement = StockMovement.objects.create(
            product=self.product,
            movement_type='restock',
            quantity_change=10,
            quantity_before=0,
            quantity_after=10,
            created_by=self.user,
        )

        self.assertEqual(movement.quantity_after, 10)
        self.assertEqual(movement.created_by, self.user)

    def test_zero_quantity_change_is_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StockMovement.objects.create(
                    product=self.product,
                    movement_type='restock',
                    quantity_change=0,
                    quantity_before=0,
                    quantity_after=0,
                )

    def test_inconsistent_quantities_are_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StockMovement.objects.create(
                    product=self.product,
                    movement_type='restock',
                    quantity_change=10,
                    quantity_before=0,
                    quantity_after=15,
                )
