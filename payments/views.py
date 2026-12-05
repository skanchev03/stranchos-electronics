import logging
import stripe

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from django.http import HttpResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Payment
from .services import (
    complete_checkout_session,
    update_payment_status,
)

logger = logging.getLogger(__name__)


class PaymentSuccessView(LoginRequiredMixin, TemplateView):
    template_name = 'payments/success.html'


class PaymentCancelView(LoginRequiredMixin, TemplateView):
    template_name = 'payments/cancel.html'


@csrf_exempt
@require_POST
def stripe_webhook(request):
    payload = request.body
    signature = request.headers.get('Stripe-Signature')

    if not signature:
        return HttpResponseBadRequest('Missing Stripe signature.')

    try:
        event = stripe.Webhook.construct_event(
            payload,
            signature,
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponseBadRequest(
            'Invalid webhook signature or payload.'
        )

    session = event.data.object

    try:
        if event.type in [
            'checkout.session.completed',
            'checkout.session.async_payment_succeeded',
        ]:
            complete_checkout_session(session)

        elif event.type == 'checkout.session.async_payment_failed':
            update_payment_status(
                session,
                Payment.Status.FAILED,
                failure_reason='Stripe reported that the payment failed.',
            )

        elif event.type == 'checkout.session.expired':
            update_payment_status(
                session,
                Payment.Status.CANCELLED,
                failure_reason='Stripe Checkout Session expired.',
            )

    except Exception:
        logger.exception(
            'Failed to process Stripe event %s (event ID: %s)',
            event.type,
            event.id,
        )
        return HttpResponse(status=500)

    return HttpResponse(status=200)
