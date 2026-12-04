from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address
from catalog.models import Brand, Product, ProductTranslation
from inventory.models import Stock

from .models import Order, OrderItem
from .services import create_order, get_delivery_details


User = get_user_model()


class OrderCreationTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='orderuser',
            email='order@example.com',
            password='test-password-123',
        )

        self.other_user = User.objects.create_user(
            username='otheruser',
            email='other@example.com',
            password='test-password-123',
        )

        self.brand = Brand.objects.create()

        self.product = Product.objects.create(
            sku='TEST-ORDER-001',
            brand=self.brand,
            price=Decimal('100.00'),
        )

        ProductTranslation.objects.create(
            product=self.product,
            language='en',
            name='Test Product',
            slug='test-product',
            description='A product for testing orders.',
        )

        self.stock = Stock.objects.create(
            product=self.product,
            quantity=10,
        )

        self.checkout_data = {
            'email': 'order@example.com',
            'recipient_name': 'Test Customer',
            'phone_number': '+359888123456',
            'address_line_1': 'Test Street 10',
            'address_line_2': '',
            'city': 'Sofia',
            'postal_code': '1000',
            'country': 'Bulgaria',
            'delivery_instructions': '',
            'saved_address': None,
        }

        self.cart_items = [{
            'product': self.product,
            'quantity': 2,
            'price': Decimal('100.00'),
            'total_price': Decimal('200.00'),
        }]

    def test_create_order(self):
        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.email, 'order@example.com')

    def test_create_order_items(self):
        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        item = order.items.get()

        self.assertEqual(item.product, self.product)
        self.assertEqual(item.product_name, 'Test Product')
        self.assertEqual(item.product_sku, 'TEST-ORDER-001')
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.price, Decimal('100.00'))
        self.assertEqual(item.total_price, Decimal('200.00'))

    def test_order_totals(self):
        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        self.assertEqual(order.subtotal, Decimal('200.00'))
        self.assertEqual(order.shipping_cost, Decimal('0.00'))
        self.assertEqual(order.total, Decimal('200.00'))

    def test_stock_is_reserved_when_order_is_created(self):
        create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 10)
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertEqual(self.stock.available_quantity, 8)

    def test_order_creation_uses_current_regular_price(self):
        self.product.price = Decimal('120.00')
        self.product.save()

        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        item = order.items.get()

        self.assertEqual(item.price, Decimal('120.00'))
        self.assertEqual(order.subtotal, Decimal('240.00'))
        self.assertEqual(order.total, Decimal('240.00'))

    def test_order_creation_uses_current_sale_price(self):
        self.product.sale_price = Decimal('85.00')
        self.product.save()

        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        item = order.items.get()

        self.assertEqual(item.price, Decimal('85.00'))
        self.assertEqual(order.subtotal, Decimal('170.00'))
        self.assertEqual(order.total, Decimal('170.00'))

    def test_product_without_translation_uses_sku(self):
        self.product.translations.all().delete()

        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        self.assertEqual(
            order.items.get().product_name,
            self.product.sku,
        )

    def test_empty_cart_cannot_create_order(self):
        with self.assertRaises(ValueError):
            create_order(
                self.user,
                self.checkout_data,
                [],
            )

        self.assertEqual(Order.objects.count(), 0)

    def test_insufficient_stock_prevents_order_creation(self):
        self.stock.quantity = 1
        self.stock.save()

        with self.assertRaises(ValueError):
            create_order(
                self.user,
                self.checkout_data,
                self.cart_items,
            )

        self.assertEqual(Order.objects.count(), 0)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_inactive_product_prevents_order_creation(self):
        self.product.is_active = False
        self.product.save()

        with self.assertRaises(ValueError):
            create_order(
                self.user,
                self.checkout_data,
                self.cart_items,
            )

        self.assertEqual(Order.objects.count(), 0)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_order_creation_rolls_back_stock_reservation_on_failure(self):
        with patch(
            'orders.services.OrderItem.objects.bulk_create',
            side_effect=RuntimeError('Simulated failure'),
        ):
            with self.assertRaises(RuntimeError):
                create_order(
                    self.user,
                    self.checkout_data,
                    self.cart_items,
                )

        self.stock.refresh_from_db()

        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_order_stores_delivery_address_snapshot(self):
        order = create_order(
            self.user,
            self.checkout_data,
            self.cart_items,
        )

        self.assertEqual(order.recipient_name, 'Test Customer')
        self.assertEqual(order.address_line_1, 'Test Street 10')
        self.assertEqual(order.city, 'Sofia')
        self.assertEqual(order.postal_code, '1000')

    def test_saved_address_is_used(self):
        address = Address.objects.create(
            user=self.user,
            label='Home',
            recipient_name='Saved Customer',
            phone_number='+359888123456',
            address_line_1='Saved Street 20',
            city='Plovdiv',
            postal_code='4000',
            country='Bulgaria',
        )

        checkout_data = {
            **self.checkout_data,
            'saved_address': address,
        }

        order = create_order(
            self.user,
            checkout_data,
            self.cart_items,
        )

        self.assertEqual(order.recipient_name, 'Saved Customer')
        self.assertEqual(order.address_line_1, 'Saved Street 20')
        self.assertEqual(order.city, 'Plovdiv')

    def test_another_users_address_is_rejected(self):
        address = Address.objects.create(
            user=self.other_user,
            label='Home',
            recipient_name='Other Customer',
            phone_number='+359888123456',
            address_line_1='Other Street 20',
            city='Varna',
            postal_code='9000',
            country='Bulgaria',
        )

        checkout_data = {
            **self.checkout_data,
            'saved_address': address,
        }

        with self.assertRaises(ValueError):
            create_order(
                self.user,
                checkout_data,
                self.cart_items,
            )

        self.assertEqual(Order.objects.count(), 0)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_multiple_products_are_included_in_order(self):
        second_product = Product.objects.create(
            sku='TEST-ORDER-002',
            brand=self.brand,
            price=Decimal('50.00'),
        )

        Stock.objects.create(
            product=second_product,
            quantity=5,
        )

        cart_items = self.cart_items + [{
            'product': second_product,
            'quantity': 3,
            'price': Decimal('50.00'),
            'total_price': Decimal('150.00'),
        }]

        order = create_order(
            self.user,
            self.checkout_data,
            cart_items,
        )

        self.assertEqual(order.items.count(), 2)
        self.assertEqual(order.subtotal, Decimal('350.00'))
        self.assertEqual(order.total, Decimal('350.00'))

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 2)

        second_stock = Stock.objects.get(product=second_product)
        self.assertEqual(second_stock.reserved_quantity, 3)


class OrderViewTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='viewuser',
            email='view@example.com',
            password='test-password-123',
        )

        self.other_user = User.objects.create_user(
            username='otherviewuser',
            email='other-view@example.com',
            password='test-password-123',
        )

        brand = Brand.objects.create()

        product = Product.objects.create(
            sku='TEST-VIEW-001',
            brand=brand,
            price=Decimal('100.00'),
        )

        ProductTranslation.objects.create(
            product=product,
            language='en',
            name='View Test Product',
            slug='view-test-product',
            description='A product for testing order views.',
        )

        Stock.objects.create(
            product=product,
            quantity=10,
        )

        checkout_data = {
            'email': self.user.email,
            'recipient_name': 'View Customer',
            'phone_number': '+359888123456',
            'address_line_1': 'View Street 10',
            'address_line_2': '',
            'city': 'Sofia',
            'postal_code': '1000',
            'country': 'Bulgaria',
            'delivery_instructions': '',
            'saved_address': None,
        }

        cart_items = [{
            'product': product,
            'quantity': 2,
            'price': Decimal('100.00'),
            'total_price': Decimal('200.00'),
        }]

        self.order = create_order(
            self.user,
            checkout_data,
            cart_items,
        )

        self.client.login(
            username='viewuser',
            password='test-password-123',
        )

    def test_order_list_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse('orders:list'))

        self.assertEqual(response.status_code, 302)

    def test_order_list_displays_users_orders(self):
        response = self.client.get(reverse('orders:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'Order #{self.order.pk}')
        self.assertIn(self.order, response.context['orders'])

    def test_order_list_does_not_display_other_users_orders(self):
        self.order.user = self.other_user
        self.order.save(update_fields=['user'])

        response = self.client.get(reverse('orders:list'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, f'Order #{self.order.pk}')

    def test_order_detail_displays_order_information(self):
        response = self.client.get(
            reverse('orders:detail', kwargs={'pk': self.order.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'View Test Product')
        self.assertContains(response, 'View Street 10')
        self.assertContains(response, '200.00')

    def test_order_detail_requires_login(self):
        self.client.logout()

        response = self.client.get(
            reverse('orders:detail', kwargs={'pk': self.order.pk})
        )

        self.assertEqual(response.status_code, 302)

    def test_user_cannot_view_another_users_order(self):
        self.order.user = self.other_user
        self.order.save(update_fields=['user'])

        response = self.client.get(
            reverse('orders:detail', kwargs={'pk': self.order.pk})
        )

        self.assertEqual(response.status_code, 404)

    def test_order_detail_displays_cancel_button_for_pending_order(self):
        response = self.client.get(
            reverse('orders:detail', kwargs={'pk': self.order.pk})
        )

        self.assertContains(response, 'Cancel Order')

    def test_order_detail_hides_cancel_button_for_non_pending_order(self):
        self.order.status = Order.Status.PROCESSING
        self.order.save(update_fields=['status'])

        response = self.client.get(
            reverse('orders:detail', kwargs={'pk': self.order.pk})
        )

        self.assertNotContains(response, 'Cancel Order')

    def test_cancel_order_uses_post(self):
        response = self.client.get(
            reverse('orders:cancel', kwargs={'pk': self.order.pk})
        )

        self.assertEqual(response.status_code, 405)

    def test_cancel_order_redirects_to_detail(self):
        response = self.client.post(
            reverse('orders:cancel', kwargs={'pk': self.order.pk})
        )

        self.assertRedirects(
            response,
            reverse('orders:detail', kwargs={'pk': self.order.pk}),
        )

    def test_cancel_order_updates_status_and_releases_stock(self):
        response = self.client.post(
            reverse('orders:cancel', kwargs={'pk': self.order.pk})
        )

        self.assertRedirects(
            response,
            reverse('orders:detail', kwargs={'pk': self.order.pk}),
        )

        self.order.refresh_from_db()
        stock = Stock.objects.get(product=self.order.items.get().product)

        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(stock.reserved_quantity, 0)

    def test_user_cannot_cancel_another_users_order(self):
        self.order.user = self.other_user
        self.order.save(update_fields=['user'])

        response = self.client.post(
            reverse('orders:cancel', kwargs={'pk': self.order.pk})
        )

        self.assertEqual(response.status_code, 404)

        stock = Stock.objects.get(product=self.order.items.get().product)
        self.assertEqual(stock.reserved_quantity, 2)

    def test_cancel_order_requires_login(self):
        self.client.logout()

        response = self.client.post(
            reverse('orders:cancel', kwargs={'pk': self.order.pk})
        )

        self.assertEqual(response.status_code, 302)

        stock = Stock.objects.get(product=self.order.items.get().product)
        self.assertEqual(stock.reserved_quantity, 2)

    def test_cancel_order_shows_success_message(self):
        response = self.client.post(
            reverse('orders:cancel', kwargs={'pk': self.order.pk}),
            follow=True,
        )

        self.assertContains(response, f'Order #{self.order.pk} has been cancelled.')