from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import DetailView, ListView, View

from .models import Order
from .services import cancel_order


class OrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = 'orders/order_list.html'
    context_object_name = 'orders'
    paginate_by = 10

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .order_by('-created_at')
        )


class OrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = 'orders/order_detail.html'
    context_object_name = 'order'

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .prefetch_related('items__product__translations')
        )


class OrderCancelView(LoginRequiredMixin, View):

    def post(self, request, *args, **kwargs):
        order = get_object_or_404(
            Order,
            pk=kwargs['pk'],
            user=request.user,
        )

        try:
            cancel_order(order.pk, request.user)
        except ValueError as error:
            messages.error(request, str(error))
        else:
            messages.success(
                request,
                f'Order #{order.pk} has been cancelled.',
            )

        return redirect('orders:detail', pk=order.pk)
