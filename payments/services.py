from decimal import Decimal, ROUND_HALF_UP

import stripe

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Payment
from inventory.services import finalize_stock
from orders.models import Order


def to_stripe_amount(amount):
    """Convert a Decimal EUR amount into cents."""
    return int(
        (Decimal(amount) * 100).quantize(
            Decimal('1'),
            rounding=ROUND_HALF_UP,
        )
    )


def create_checkout_session(order, success_url, cancel_url):
    """
    Create a Stripe Checkout Session for a pending order.
    """

    if order.status != order.Status.PENDING:
        raise ValueError('Only pending orders can be paid.')

    if order.total <= Decimal('0.00'):
        raise ValueError('Order total must be greater than zero.')

    if not settings.STRIPE_SECRET_KEY:
        raise ValueError('Stripe secret key is not configured.')

    stripe.api_key = settings.STRIPE_SECRET_KEY

    currency = settings.DEFAULT_CURRENCY.lower()

    payment = Payment.objects.create(
        order=order,
        amount=order.total,
        currency=currency,
    )

    line_items = []

    for item in order.items.all():
        line_items.append({
            'price_data': {
                'currency': currency,
                'product_data': {
                    'name': item.product_name,
                },
                'unit_amount': to_stripe_amount(item.price),
            },
            'quantity': item.quantity,
        })

    if order.shipping_cost > Decimal('0.00'):
        line_items.append({
            'price_data': {
                'currency': currency,
                'product_data': {
                    'name': 'Shipping',
                },
                'unit_amount': to_stripe_amount(order.shipping_cost),
            },
            'quantity': 1,
        })

    try:
        session = stripe.checkout.Session.create(
            mode='payment',
            line_items=line_items,
            customer_email=order.email,
            client_reference_id=str(order.pk),
            metadata={
                'order_id': str(order.pk),
                'payment_id': str(payment.pk),
            },
            success_url=success_url,
            cancel_url=cancel_url,
            expires_at=int(
                (timezone.now() + timezone.timedelta(minutes=30)).timestamp()
            ),
            idempotency_key=f'payment-{payment.pk}',
        )

    except stripe.StripeError as error:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = str(error)
        payment.save(
            update_fields=['status', 'failure_reason', 'updated_at'],
        )
        raise

    payment.stripe_session_id = session.id
    payment.save(
        update_fields=['stripe_session_id', 'updated_at'],
    )

    return payment, session.url


@transaction.atomic
def complete_checkout_session(session):
    metadata = session.metadata or {}

    if hasattr(metadata, 'to_dict'):
        metadata = metadata.to_dict()

    payment_id = metadata.get('payment_id')
    order_id = metadata.get('order_id')

    if not payment_id or not order_id:
        raise ValueError('Stripe session is missing payment metadata.')

    payment = (
        Payment.objects
        .select_for_update()
        .filter(pk=payment_id)
        .first()
    )

    if payment is None:
        raise ValueError('Payment record not found.')

    order = (
        Order.objects
        .select_for_update()
        .get(pk=order_id)
    )

    # Verify that the session belongs to this payment and order.
    if payment.order_id != order.pk:
        raise ValueError('Payment and order do not match.')

    if payment.stripe_session_id != session.id:
        raise ValueError('Stripe session ID does not match.')

    if session.payment_status != 'paid':
        return False

    if session.currency.lower() != payment.currency.lower():
        raise ValueError('Payment currency does not match.')

    if session.amount_total != to_stripe_amount(payment.amount):
        raise ValueError('Payment amount does not match.')

    # A repeated notification must not finalize stock again.
    if (
        payment.status == Payment.Status.SUCCEEDED
        and order.status == Order.Status.PAID
    ):
        return True

    if payment.status != Payment.Status.PENDING:
        raise ValueError('This payment is no longer pending.')

    if order.status != Order.Status.PENDING:
        raise ValueError('This order is no longer pending.')

    # Finalize stock and update both records in this transaction.
    finalize_stock(order)

    payment_intent = session.payment_intent
    if hasattr(payment_intent, 'id'):
        payment_intent = payment_intent.id

    payment.status = Payment.Status.SUCCEEDED
    payment.stripe_payment_intent_id = payment_intent or None
    payment.paid_at = timezone.now()
    payment.failure_reason = ''
    payment.save(
        update_fields=[
            'status',
            'stripe_payment_intent_id',
            'paid_at',
            'failure_reason',
            'updated_at',
        ],
    )

    order.status = Order.Status.PAID
    order.save(update_fields=['status', 'updated_at'])

    # Send the confirmation only after the transaction commits.
    def queue_confirmation_email():
        from orders.tasks import send_order_confirmation_email
        send_order_confirmation_email.delay(order.pk)

    transaction.on_commit(
        queue_confirmation_email,
        robust=True,
    )

    return True


@transaction.atomic
def update_payment_status(session, new_status, failure_reason=''):
    payment = (
        Payment.objects
        .select_for_update()
        .filter(stripe_session_id=session.id)
        .first()
    )

    if payment is None:
        raise ValueError('Payment for Stripe session not found.')

    order = Order.objects.select_for_update().get(
        pk=payment.order_id,
    )

    if payment.status == Payment.Status.SUCCEEDED:
        return False

    if order.status != Order.Status.PENDING:
        return False

    if payment.status != Payment.Status.PENDING:
        return False

    payment.status = new_status
    payment.failure_reason = failure_reason

    payment.save(
        update_fields=[
            'status',
            'failure_reason',
            'updated_at',
        ],
    )

    return True
