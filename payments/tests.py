from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Brand, Product, ProductTranslation
from inventory.models import Stock, StockMovement
from orders.models import Order
from orders.services import create_order

from .models import Payment
from .services import (
    complete_checkout_session,
    create_checkout_session,
    to_stripe_amount,
    update_payment_status,
)


User = get_user_model()


class StripeSession(dict):
    """Dictionary supporting both Stripe-style key and attribute access."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


class PaymentTestSetup(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='paymentuser',
            email='payment@example.com',
            password='test-password-123',
        )

        self.brand = Brand.objects.create()

        self.product = Product.objects.create(
            sku='TEST-PAYMENT-001',
            brand=self.brand,
            price=Decimal('100.00'),
        )

        ProductTranslation.objects.create(
            product=self.product,
            language='en',
            name='Payment Test Product',
            slug='payment-test-product',
            description='A product for payment testing.',
        )

        self.stock = Stock.objects.create(
            product=self.product,
            quantity=10,
        )

        self.checkout_data = {
            'email': 'payment@example.com',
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

        self.order = self.create_test_order()

    def create_test_order(self):
        return create_order(
            user=self.user,
            checkout_data=self.checkout_data,
            cart_items=self.cart_items,
        )

    def create_payment(self, order=None):
        order = order or self.order

        return Payment.objects.create(
            order=order,
            amount=order.total,
            currency='eur',
            stripe_session_id='cs_test_123',
        )

    def create_stripe_session(self, payment=None, **overrides):
        payment = payment or Payment.objects.get(
            order=self.order,
        )

        data = {
            'id': payment.stripe_session_id,
            'metadata': {
                'payment_id': str(payment.pk),
                'order_id': str(payment.order_id),
            },
            'payment_status': 'paid',
            'amount_total': to_stripe_amount(payment.amount),
            'currency': payment.currency,
            'payment_intent': 'pi_test_123',
        }

        data.update(overrides)

        return StripeSession(data)


class StripeAmountTests(TestCase):

    def test_convert_eur_to_cents(self):
        self.assertEqual(
            to_stripe_amount(Decimal('299.99')),
            29999,
        )

    def test_convert_whole_amount_to_cents(self):
        self.assertEqual(
            to_stripe_amount(Decimal('19.00')),
            1900,
        )

    def test_convert_small_amount_to_cents(self):
        self.assertEqual(
            to_stripe_amount(Decimal('0.99')),
            99,
        )


class CheckoutSessionCreationTests(PaymentTestSetup):

    @override_settings(
        STRIPE_SECRET_KEY='sk_test_fake',
        DEFAULT_CURRENCY='eur',
    )
    @patch('payments.services.stripe.checkout.Session.create')
    def test_create_checkout_session(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_123',
            url='https://checkout.stripe.com/test',
        )

        payment, checkout_url = create_checkout_session(
            order=self.order,
            success_url='https://example.com/payments/success/',
            cancel_url='https://example.com/payments/cancel/',
        )

        self.assertEqual(payment.order, self.order)
        self.assertEqual(payment.amount, Decimal('200.00'))
        self.assertEqual(payment.currency, 'eur')
        self.assertEqual(payment.stripe_session_id, 'cs_test_123')
        self.assertEqual(
            checkout_url,
            'https://checkout.stripe.com/test',
        )

        self.assertEqual(
            mock_create.call_args.kwargs['mode'],
            'payment',
        )

        self.assertEqual(
            mock_create.call_args.kwargs['line_items'][0]['price_data']['unit_amount'],
            10000,
        )

    @override_settings(
        STRIPE_SECRET_KEY='sk_test_fake',
        DEFAULT_CURRENCY='eur',
    )
    @patch('payments.services.stripe.checkout.Session.create')
    def test_checkout_session_uses_correct_quantity(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_123',
            url='https://checkout.stripe.com/test',
        )

        create_checkout_session(
            self.order,
            'https://example.com/success/',
            'https://example.com/cancel/',
        )

        line_item = mock_create.call_args.kwargs['line_items'][0]

        self.assertEqual(line_item['quantity'], 2)

    @override_settings(
        STRIPE_SECRET_KEY='sk_test_fake',
        DEFAULT_CURRENCY='eur',
    )
    @patch('payments.services.stripe.checkout.Session.create')
    def test_checkout_session_includes_shipping(self, mock_create):
        self.order.shipping_cost = Decimal('5.00')
        self.order.total = Decimal('205.00')
        self.order.save()

        mock_create.return_value = SimpleNamespace(
            id='cs_test_shipping',
            url='https://checkout.stripe.com/test',
        )

        create_checkout_session(
            self.order,
            'https://example.com/success/',
            'https://example.com/cancel/',
        )

        line_items = mock_create.call_args.kwargs['line_items']

        self.assertEqual(len(line_items), 2)
        self.assertEqual(
            line_items[1]['price_data']['unit_amount'],
            500,
        )

    def test_non_pending_order_cannot_be_paid(self):
        self.order.status = Order.Status.CANCELLED
        self.order.save()

        with self.assertRaises(ValueError):
            create_checkout_session(
                self.order,
                'https://example.com/success/',
                'https://example.com/cancel/',
            )

    @override_settings(STRIPE_SECRET_KEY='')
    def test_missing_stripe_secret_key_is_rejected(self):
        with self.assertRaises(ValueError):
            create_checkout_session(
                self.order,
                'https://example.com/success/',
                'https://example.com/cancel/',
            )

        self.assertEqual(Payment.objects.count(), 0)

    @override_settings(STRIPE_SECRET_KEY='sk_test_fake')
    def test_zero_value_order_cannot_be_paid(self):
        self.order.total = Decimal('0.00')
        self.order.save()

        with self.assertRaises(ValueError):
            create_checkout_session(
                self.order,
                'https://example.com/success/',
                'https://example.com/cancel/',
            )


class SuccessfulPaymentTests(PaymentTestSetup):

    def setUp(self):
        super().setUp()
        self.payment = self.create_payment()
        self.session = self.create_stripe_session(self.payment)

    def test_successful_payment_updates_payment_status(self):
        complete_checkout_session(self.session)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.SUCCEEDED,
        )

    def test_successful_payment_updates_order_status(self):
        complete_checkout_session(self.session)

        self.order.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.Status.PAID,
        )

    def test_successful_payment_sets_paid_at(self):
        complete_checkout_session(self.session)

        self.payment.refresh_from_db()

        self.assertIsNotNone(self.payment.paid_at)

    def test_successful_payment_saves_payment_intent(self):
        complete_checkout_session(self.session)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.stripe_payment_intent_id,
            'pi_test_123',
        )

    def test_successful_payment_finalizes_stock(self):
        complete_checkout_session(self.session)

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 8)
        self.assertEqual(self.stock.reserved_quantity, 0)
        self.assertEqual(self.stock.available_quantity, 8)

    def test_successful_payment_creates_stock_movement(self):
        complete_checkout_session(self.session)

        movement = StockMovement.objects.get(
            product=self.product,
            movement_type='sale',
        )

        self.assertEqual(movement.quantity_change, -2)
        self.assertEqual(movement.quantity_before, 10)
        self.assertEqual(movement.quantity_after, 8)
        self.assertEqual(movement.created_by, self.user)

    def test_duplicate_successful_event_does_not_deduct_stock_twice(self):
        complete_checkout_session(self.session)
        complete_checkout_session(self.session)

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 8)
        self.assertEqual(self.stock.reserved_quantity, 0)

        self.assertEqual(
            StockMovement.objects.filter(
                product=self.product,
                movement_type='sale',
            ).count(),
            1,
        )

    def test_unpaid_session_does_not_finalize_stock(self):
        self.session['payment_status'] = 'unpaid'

        result = complete_checkout_session(self.session)

        self.assertFalse(result)

        self.stock.refresh_from_db()
        self.payment.refresh_from_db()

        self.assertEqual(self.stock.quantity, 10)
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

    def test_incorrect_payment_amount_is_rejected(self):
        self.session['amount_total'] = 10000

        with self.assertRaises(ValueError):
            complete_checkout_session(self.session)

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 10)
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_incorrect_payment_currency_is_rejected(self):
        self.session['currency'] = 'usd'

        with self.assertRaises(ValueError):
            complete_checkout_session(self.session)

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 10)
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_missing_payment_metadata_is_rejected(self):
        self.session['metadata'] = {}

        with self.assertRaises(ValueError):
            complete_checkout_session(self.session)

    def test_incorrect_session_id_is_rejected(self):
        self.session['id'] = 'cs_different_session'

        with self.assertRaises(ValueError):
            complete_checkout_session(self.session)

    def test_cancelled_order_cannot_be_paid(self):
        self.order.status = Order.Status.CANCELLED
        self.order.save()

        with self.assertRaises(ValueError):
            complete_checkout_session(self.session)

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 10)
        self.assertEqual(self.stock.reserved_quantity, 2)


class PaymentStatusUpdateTests(PaymentTestSetup):

    def setUp(self):
        super().setUp()
        self.payment = self.create_payment()
        self.session = self.create_stripe_session(self.payment)

    def test_failed_payment_updates_status(self):
        result = update_payment_status(
            self.session,
            Payment.Status.FAILED,
            'Payment declined.',
        )

        self.payment.refresh_from_db()

        self.assertTrue(result)
        self.assertEqual(
            self.payment.status,
            Payment.Status.FAILED,
        )
        self.assertEqual(
            self.payment.failure_reason,
            'Payment declined.',
        )

    def test_expired_session_updates_payment_status(self):
        result = update_payment_status(
            self.session,
            Payment.Status.CANCELLED,
            'Checkout Session expired.',
        )

        self.payment.refresh_from_db()

        self.assertTrue(result)
        self.assertEqual(
            self.payment.status,
            Payment.Status.CANCELLED,
        )

    def test_failed_payment_does_not_release_stock_immediately(self):
        update_payment_status(
            self.session,
            Payment.Status.FAILED,
            'Payment declined.',
        )

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, 10)
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_successful_payment_cannot_be_overwritten(self):
        complete_checkout_session(self.session)

        result = update_payment_status(
            self.session,
            Payment.Status.FAILED,
            'Late failure event.',
        )

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertFalse(result)
        self.assertEqual(
            self.payment.status,
            Payment.Status.SUCCEEDED,
        )
        self.assertEqual(
            self.order.status,
            Order.Status.PAID,
        )

    def test_missing_payment_is_rejected(self):
        self.session['id'] = 'cs_unknown'

        with self.assertRaises(ValueError):
            update_payment_status(
                self.session,
                Payment.Status.FAILED,
            )


class StripeWebhookTests(PaymentTestSetup):

    def setUp(self):
        super().setUp()
        self.payment = self.create_payment()
        self.session = self.create_stripe_session(self.payment)
        self.url = reverse('payments:webhook')

    def make_event(self, event_type, session=None):
        return SimpleNamespace(
            id='evt_test_123',
            type=event_type,
            data=SimpleNamespace(
                object=session or self.session,
            ),
        )

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_successful_webhook_returns_200(self, mock_construct):
        mock_construct.return_value = self.make_event(
            'checkout.session.completed',
        )

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.Status.PAID,
        )

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_async_payment_success_webhook(self, mock_construct):
        mock_construct.return_value = self.make_event(
            'checkout.session.async_payment_succeeded',
        )

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.Status.PAID,
        )

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_failed_payment_webhook(self, mock_construct):
        mock_construct.return_value = self.make_event(
            'checkout.session.async_payment_failed',
        )

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 200)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.FAILED,
        )

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_expired_session_webhook(self, mock_construct):
        mock_construct.return_value = self.make_event(
            'checkout.session.expired',
        )

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 200)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.CANCELLED,
        )

    def test_webhook_rejects_missing_signature(self):
        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_webhook_rejects_invalid_signature(self, mock_construct):
        mock_construct.side_effect = ValueError('Invalid signature')

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='invalid_signature',
        )

        self.assertEqual(response.status_code, 400)

    def test_webhook_rejects_get_requests(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_unknown_webhook_event_returns_200(self, mock_construct):
        mock_construct.return_value = self.make_event(
            'some.unhandled.event',
        )

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 200)

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payments.views.stripe.Webhook.construct_event')
    def test_webhook_returns_500_when_processing_fails(self, mock_construct):
        self.session['amount_total'] = 1

        mock_construct.return_value = self.make_event(
            'checkout.session.completed',
        )

        response = self.client.post(
            self.url,
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 500)
