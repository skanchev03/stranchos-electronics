import logging

import stripe

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, TemplateView

from catalog.models import Product
from orders.services import cancel_order, create_order
from payments.services import create_checkout_session
from promotions.services import CouponError

from .cart import Cart
from .forms import CartAddProductForm, CheckoutForm


logger = logging.getLogger(__name__)


class CartDetailView(TemplateView):
    template_name = 'cart/cart_detail.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        cart = Cart(self.request)

        context['cart'] = cart
        return context


class CartAddView(FormView):
    form_class = CartAddProductForm

    def form_valid(self, form):
        product = get_object_or_404(
            Product,
            pk=self.kwargs['product_id'],
            is_active=True,
        )

        cart = Cart(self.request)

        try:
            cart.add(
                product=product,
                quantity=form.cleaned_data['quantity'],
                override_quantity=form.cleaned_data['override'],
            )
        except ValueError as error:
            messages.error(self.request, str(error))
            return redirect('cart:detail')

        messages.success(
            self.request,
            'Product added to your cart.',
        )

        return redirect('cart:detail')

    def form_invalid(self, form):
        messages.error(
            self.request,
            'Please enter a valid quantity (at least 1).',
        )
        return redirect('cart:detail')


class CartUpdateView(FormView):
    form_class = CartAddProductForm

    def form_valid(self, form):
        product = get_object_or_404(
            Product,
            pk=self.kwargs['product_id'],
            is_active=True,
        )

        cart = Cart(self.request)

        try:
            cart.update(
                product=product,
                quantity=form.cleaned_data['quantity'],
            )
        except ValueError as error:
            messages.error(self.request, str(error))
            return redirect('cart:detail')

        messages.success(
            self.request,
            'Cart quantity updated.',
        )

        return redirect('cart:detail')

    def form_invalid(self, form):
        messages.error(
            self.request,
            'Please enter a valid quantity (at least 1).',
        )
        return redirect('cart:detail')


class CartRemoveView(View):

    def post(self, request, product_id):
        product = get_object_or_404(
            Product,
            pk=product_id,
        )

        cart = Cart(request)
        cart.remove(product)

        messages.success(
            request,
            'Product removed from your cart.',
        )

        return redirect('cart:detail')


class CheckoutView(LoginRequiredMixin, FormView):
    template_name = 'cart/checkout.html'
    form_class = CheckoutForm

    def dispatch(self, request, *args, **kwargs):
        cart = Cart(request)

        if not len(cart):
            messages.warning(request, 'Your cart is empty.')
            return redirect('cart:detail')

        if cart.has_stock_issues:
            messages.error(
                request,
                'Please resolve the stock issues before checkout.',
            )
            return redirect('cart:detail')

        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        cart = Cart(self.request)
        context['cart'] = cart
        context['cart_items'] = list(cart)
        context['cart_total'] = cart.get_total_price()

        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        cart = Cart(self.request)
        items = list(cart)

        if not items:
            messages.warning(self.request, 'Your cart is empty.')
            return redirect('cart:detail')

        unavailable_items = [
            item for item in items
            if not item['is_available']
        ]

        if unavailable_items:
            messages.error(
                self.request,
                'Some products no longer have sufficient stock. '
                'Please review your cart.',
            )
            return redirect('cart:detail')

        try:
            order = create_order(
                user=self.request.user,
                checkout_data=form.cleaned_data,
                cart_items=items,
            )
        except CouponError as error:
            form.add_error('coupon_code', str(error))
            return self.form_invalid(form)
        except ValueError as error:
            messages.error(self.request, str(error))
            return redirect('cart:detail')

        success_url = (
            self.request.build_absolute_uri(
                reverse('payments:success')
            )
            + '?session_id={CHECKOUT_SESSION_ID}'
        )

        cancel_url = (
            self.request.build_absolute_uri(
                reverse('payments:cancel')
            )
            + f'?order_id={order.pk}'
        )

        try:
            payment, checkout_url = create_checkout_session(
                order=order,
                success_url=success_url,
                cancel_url=cancel_url,
            )
        except (ValueError, stripe.StripeError):
            logger.exception(
                'Failed to create Stripe Checkout Session for order %s',
                order.pk,
            )

            cancel_order(
                order_id=order.pk,
                user=self.request.user,
            )

            messages.error(
                self.request,
                'We could not start your payment. Please try again.',
            )
            return redirect('orders:detail', pk=order.pk)

        cart.clear()
        return redirect(checkout_url)
