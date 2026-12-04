from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import FormView, TemplateView

from catalog.models import Product
from orders.services import create_order

from .cart import Cart
from .forms import CartAddProductForm, CheckoutForm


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
            messages.warning(
                self.request,
                'Your cart is empty.',
            )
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
        except ValueError as error:
            messages.error(self.request, str(error))
            return redirect('cart:detail')

        # Clear the cart only after the order is successfully created.
        cart.clear()

        messages.success(
            self.request,
            f'Your order #{order.pk} has been placed successfully!',
        )

        return redirect(
            'orders:detail',
            pk=order.pk,
        )
