from django.db import transaction
from django.db.models import F

from .models import Stock, StockMovement



@transaction.atomic
def reserve_stock(cart_items):
    product_ids = [
        item['product'].pk
        for item in cart_items
    ]

    # Lock stock rows in a consistent order.
    stocks = Stock.objects.select_for_update().filter(
        product_id__in=product_ids,
    ).order_by('product_id')

    stocks_by_product = {
        stock.product_id: stock
        for stock in stocks
    }

    # Validate every item before reserving anything.
    for item in cart_items:
        product = item['product']
        quantity = item['quantity']

        if not product.is_active:
            raise ValueError(
                f'{product.sku} is no longer available.'
            )

        if quantity < 1:
            raise ValueError(
                f'Invalid quantity for {product.sku}.'
            )

        stock = stocks_by_product.get(product.pk)

        if stock is None:
            raise ValueError(
                f'{product.sku} has no stock record.'
            )

        if stock.available_quantity < quantity:
            raise ValueError(
                f'Insufficient stock for {product.sku}. '
                f'Only {stock.available_quantity} units available.'
            )

    # Reserve the validated quantities.
    for item in cart_items:
        product = item['product']
        quantity = item['quantity']

        updated = Stock.objects.filter(
            pk=stocks_by_product[product.pk].pk,
            quantity__gte=F('reserved_quantity') + quantity,
        ).update(
            reserved_quantity=F('reserved_quantity') + quantity,
        )

        if updated != 1:
            raise ValueError(
                f'Insufficient stock for {product.sku}.'
            )


@transaction.atomic
def release_stock(order):
    """
    Release stock reserved by a pending order.

    The caller is responsible for locking the order and checking
    that its status allows cancellation.
    """
    order_items = list(
        order.items.values('product_id', 'quantity')
    )

    if not order_items:
        raise ValueError('Cannot release stock for an order without items.')

    # Aggregate quantities by product, in case an order contains
    # more than one line for the same product.
    quantities_by_product = {}

    for item in order_items:
        product_id = item['product_id']
        quantities_by_product[product_id] = (
            quantities_by_product.get(product_id, 0)
            + item['quantity']
        )

    product_ids = sorted(quantities_by_product)

    # Lock stock rows in a consistent order.
    stocks = list(
        Stock.objects.select_for_update()
        .filter(product_id__in=product_ids)
        .order_by('product_id')
    )

    stocks_by_product = {
        stock.product_id: stock
        for stock in stocks
    }

    # Validate all reservations before releasing any.
    for product_id, quantity in quantities_by_product.items():
        stock = stocks_by_product.get(product_id)

        if stock is None:
            raise ValueError(
                f'Missing stock record for product {product_id}.'
            )

        if stock.reserved_quantity < quantity:
            raise ValueError(
                f'Not enough reserved stock to release for product '
                f'{product_id}.'
            )

    # Release the validated quantities.
    for product_id, quantity in quantities_by_product.items():
        stock = stocks_by_product[product_id]

        updated = Stock.objects.filter(
            pk=stock.pk,
            reserved_quantity__gte=quantity,
        ).update(
            reserved_quantity=F('reserved_quantity') - quantity,
        )

        if updated != 1:
            raise ValueError(
                f'Could not release reserved stock for product {product_id}.'
            )


@transaction.atomic
def finalize_stock(order):
    """
    Finalize stock reserved by a successfully paid order.

    Decreases both physical and reserved quantities
    and records a sale movement for every product.
    """

    order_items = list(
        order.items.values('product_id', 'quantity')
    )

    if not order_items:
        raise ValueError(
            'Cannot finalize stock for an order without items.'
        )

    # Aggregate quantities by product.
    quantities_by_product = {}

    for item in order_items:
        product_id = item['product_id']
        quantities_by_product[product_id] = (
            quantities_by_product.get(product_id, 0)
            + item['quantity']
        )

    product_ids = sorted(quantities_by_product)

    # Lock stock rows in a consistent order.
    stocks = list(
        Stock.objects.select_for_update()
        .filter(product_id__in=product_ids)
        .order_by('product_id')
    )

    stocks_by_product = {
        stock.product_id: stock
        for stock in stocks
    }

    # Validate all stock records before changing anything.
    for product_id, quantity in quantities_by_product.items():
        stock = stocks_by_product.get(product_id)

        if stock is None:
            raise ValueError(
                f'Missing stock record for product {product_id}.'
            )

        if stock.quantity < quantity:
            raise ValueError(
                f'Insufficient physical stock for product {product_id}.'
            )

        if stock.reserved_quantity < quantity:
            raise ValueError(
                f'Not enough reserved stock for product {product_id}.'
            )

    # Finalize the validated quantities and record movements.
    for product_id, quantity in quantities_by_product.items():
        stock = stocks_by_product[product_id]

        quantity_before = stock.quantity
        quantity_after = quantity_before - quantity

        updated = Stock.objects.filter(
            pk=stock.pk,
            quantity__gte=quantity,
            reserved_quantity__gte=quantity,
        ).update(
            quantity=F('quantity') - quantity,
            reserved_quantity=F('reserved_quantity') - quantity,
        )

        if updated != 1:
            raise ValueError(
                f'Could not finalize stock for product {product_id}.'
            )

        StockMovement.objects.create(
            product_id=product_id,
            movement_type='sale',
            quantity_change=-quantity,
            quantity_before=quantity_before,
            quantity_after=quantity_after,
            reason=f'Order #{order.pk} paid',
            created_by=order.user,
        )
