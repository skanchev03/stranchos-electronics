from decimal import Decimal

from django.utils import timezone

from .models import Coupon, CouponUsage


class CouponError(Exception):
    """Raised when a coupon cannot be applied."""


def validate_coupon(coupon, user, subtotal):
    now = timezone.now()

    if not coupon.is_active:
        raise CouponError('This coupon is no longer active.')

    if now < coupon.valid_from or now > coupon.valid_until:
        raise CouponError('This coupon is not currently valid.')

    if subtotal < coupon.minimum_order_amount:
        raise CouponError('Your order does not meet the minimum amount.')

    if (
        coupon.usage_limit is not None
        and coupon.usage_count >= coupon.usage_limit
    ):
        raise CouponError('This coupon has reached its usage limit.')

    if coupon.usage_limit_per_user is not None:
        user_usage_count = CouponUsage.objects.filter(
            coupon=coupon,
            user=user,
        ).count()

        if user_usage_count >= coupon.usage_limit_per_user:
            raise CouponError(
                'You have reached the usage limit for this coupon.'
            )

    return coupon


def calculate_discount(coupon, subtotal):
    if coupon.discount_type == Coupon.DiscountType.PERCENTAGE:
        discount = (
            subtotal * coupon.discount_value / Decimal('100')
        )

        if coupon.maximum_discount is not None:
            discount = min(discount, coupon.maximum_discount)
    else:
        discount = coupon.discount_value

    return min(discount, subtotal).quantize(Decimal('0.01'))
