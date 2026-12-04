from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.translation import get_language

from inventory.services import reserve_stock, release_stock
from .models import Order, OrderItem


def get_delivery_details(user, checkout_data):
    saved_address = checkout_data.get('saved_address')

    if saved_address:
        if saved_address.user_id != user.pk:
            raise ValueError('Invalid delivery address.')

        return {
            'recipient_name': saved_address.recipient_name,
            'phone_number': saved_address.phone_number,
            'address_line_1': saved_address.address_line_1,
            'address_line_2': saved_address.address_line_2,
            'city': saved_address.city,
            'postal_code': saved_address.postal_code,
            'country': saved_address.country,
        }

    return {
        'recipient_name': checkout_data['recipient_name'],
        'phone_number': checkout_data['phone_number'],
        'address_line_1': checkout_data['address_line_1'],
        'address_line_2': checkout_data.get('address_line_2', ''),
        'city': checkout_data['city'],
        'postal_code': checkout_data['postal_code'],
        'country': checkout_data['country'],
    }


@transaction.atomic
def create_order(user, checkout_data, cart_items):
    cart_items = list(cart_items)

    if not cart_items:
        raise ValueError('Cannot create an order with an empty cart.')

    delivery_details = get_delivery_details(user, checkout_data)

    # Reserve stock before creating the order.
    reserve_stock(cart_items)

    language = (get_language() or 'en').split('-')[0]

    subtotal = Decimal('0.00')
    order_items = []

    for item in cart_items:
        product = item['product']
        quantity = item['quantity']

        # Retrieve the current product price from the database.
        product.refresh_from_db(
            fields=['price', 'sale_price', 'is_active', 'sku'],
        )

        if not product.is_active:
            raise ValueError(
                f'{product.sku} is no longer available.'
            )

        price = (
            product.sale_price
            if product.sale_price is not None
            else product.price
        )

        item_total = price * quantity
        subtotal += item_total

        translation = product.translations.filter(
            language=language,
        ).first()

        if translation is None:
            translation = product.translations.filter(
                language='en',
            ).first()

        product_name = translation.name if translation else product.sku

        order_items.append(
            OrderItem(
                product=product,
                product_name=product_name,
                product_sku=product.sku,
                price=price,
                quantity=quantity,
            )
        )

    shipping_cost = Decimal('0.00')

    order = Order.objects.create(
        user=user,
        email=checkout_data['email'],
        delivery_instructions=checkout_data.get(
            'delivery_instructions',
            '',
        ),
        subtotal=subtotal,
        shipping_cost=shipping_cost,
        total=subtotal + shipping_cost,
        **delivery_details,
    )

    for item in order_items:
        item.order = order

    OrderItem.objects.bulk_create(order_items)

    def queue_confirmation_email():
        from .tasks import send_order_confirmation_email
        send_order_confirmation_email.delay(order.pk)

    transaction.on_commit(
        queue_confirmation_email,
        robust=True,
    )

    return order


@transaction.atomic
def cancel_order(order_id, user):
    """
    Cancel a pending order belonging to the given user
    and release its stock reservations.
    """
    try:
        order = Order.objects.select_for_update().get(
            pk=order_id,
            user=user,
        )
    except Order.DoesNotExist:
        raise ValueError('Order not found.')

    if order.status != Order.Status.PENDING:
        raise ValueError('Only pending orders can be cancelled.')

    release_stock(order)

    order.status = Order.Status.CANCELLED
    order.save(update_fields=['status', 'updated_at'])

    return order


def expire_order(order_id):
    with transaction.atomic():
        try:
            order = Order.objects.select_for_update().get(
                pk=order_id,
            )
        except Order.DoesNotExist:
            return False

        expiration_time = timezone.now() - timedelta(minutes=30)

        if order.status != Order.Status.PENDING:
            return False

        if order.created_at > expiration_time:
            return False

        release_stock(order)

        order.status = Order.Status.EXPIRED
        order.save(update_fields=['status', 'updated_at'])

        return True