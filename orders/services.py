from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.translation import get_language

from inventory.services import reserve_stock, release_stock
from promotions.models import Coupon, CouponUsage
from promotions.services import (
    CouponError,
    calculate_discount,
    validate_coupon,
)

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

    reserve_stock(cart_items)

    language = (get_language() or 'en').split('-')[0]

    subtotal = Decimal('0.00')
    order_items = []

    for item in cart_items:
        product = item['product']
        quantity = item['quantity']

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

    coupon = None
    discount_amount = Decimal('0.00')
    coupon_code = checkout_data.get('coupon_code', '').strip().upper()

    if coupon_code:
        try:
            coupon = Coupon.objects.select_for_update().get(
                code=coupon_code,
            )
        except Coupon.DoesNotExist:
            raise CouponError('Invalid coupon code.')

        validate_coupon(coupon, user, subtotal)

        discount_amount = calculate_discount(coupon, subtotal)

    shipping_cost = Decimal('0.00')
    total = subtotal - discount_amount + shipping_cost

    order = Order.objects.create(
        user=user,
        email=checkout_data['email'],
        delivery_instructions=checkout_data.get(
            'delivery_instructions',
            '',
        ),
        subtotal=subtotal,
        shipping_cost=shipping_cost,
        discount_amount=discount_amount,
        total=total,
        coupon=coupon,
        coupon_code=coupon.code if coupon else '',
        **delivery_details,
    )

    for item in order_items:
        item.order = order

    OrderItem.objects.bulk_create(order_items)

    if coupon:
        CouponUsage.objects.create(
            coupon=coupon,
            user=user,
            order=order,
        )

        coupon.usage_count += 1
        coupon.save(update_fields=['usage_count', 'updated_at'])

    return order


def release_coupon_usage(order):
    try:
        usage = CouponUsage.objects.select_related(
            'coupon',
        ).get(order=order)
    except CouponUsage.DoesNotExist:
        return

    coupon = Coupon.objects.select_for_update().get(
        pk=usage.coupon_id,
    )

    coupon.usage_count = max(0, coupon.usage_count - 1)
    coupon.save(update_fields=['usage_count', 'updated_at'])

    usage.delete()


@transaction.atomic
def cancel_order(order_id, user):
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
    release_coupon_usage(order)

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
        release_coupon_usage(order)

        order.status = Order.Status.EXPIRED
        order.save(update_fields=['status', 'updated_at'])

        return True
