import logging
import stripe

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import Order
from .services import expire_order
from payments.models import Payment


logger = logging.getLogger(__name__)


@shared_task
def send_order_confirmation_email(order_id):
    try:
        order = Order.objects.select_related('user').get(pk=order_id)
    except Order.DoesNotExist:
        return f'Order {order_id} does not exist.'

    subject = f'Order #{order.pk} confirmation'

    message = (
        f'Hello {order.recipient_name},\n\n'
        f'Thank you for your order!\n\n'
        f'Order number: #{order.pk}\n'
        f'Total: {order.total} {settings.DEFAULT_CURRENCY if hasattr(settings, "DEFAULT_CURRENCY") else ""}\n'
        f'Status: {order.get_status_display()}\n\n'
        'We will keep you updated about your order.'
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[order.email],
        fail_silently=False,
    )

    return f'Confirmation email sent for order {order.pk}.'


@shared_task
def expire_pending_orders():
    from datetime import timedelta
    from django.utils import timezone

    expiration_time = timezone.now() - timedelta(minutes=30)

    if settings.STRIPE_SECRET_KEY:
        stripe.api_key = settings.STRIPE_SECRET_KEY

    expired_count = 0

    pending_orders = Order.objects.filter(
        status=Order.Status.PENDING,
        created_at__lte=expiration_time,
    ).values_list('pk', flat=True)

    for order_id in pending_orders.iterator():
        payment = (
            Payment.objects
            .filter(
                order_id=order_id,
                status=Payment.Status.PENDING,
            )
            .exclude(stripe_session_id__isnull=True)
            .exclude(stripe_session_id='')
            .order_by('-created_at')
            .first()
        )

        if payment:
            if not settings.STRIPE_SECRET_KEY:
                logger.error(
                    'Cannot expire order %s: Stripe secret key is missing.',
                    order_id,
                )
                continue

            try:
                session = stripe.checkout.Session.retrieve(
                    payment.stripe_session_id,
                )

                if session.status == 'open':
                    session = stripe.checkout.Session.expire(
                        payment.stripe_session_id,
                    )

                # Never release stock while Stripe could still accept payment.
                if session.status != 'expired':
                    continue

                payment.status = Payment.Status.CANCELLED
                payment.save(update_fields=['status', 'updated_at'])

            except stripe.StripeError:
                logger.exception(
                    'Could not expire Stripe session for order %s.',
                    order_id,
                )
                continue

        if expire_order(order_id):
            expired_count += 1

    return f'Expired {expired_count} orders.'
