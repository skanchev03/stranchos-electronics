from decimal import Decimal

from catalog.models import Product
from inventory.models import Stock


class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get('cart')

        if cart is None:
            cart = self.session['cart'] = {}

        self.cart = cart

    def add(self, product, quantity=1, override_quantity=False):
        product_id = str(product.id)

        if not product.is_active:
            raise ValueError('This product is unavailable.')

        stock = Stock.objects.filter(product_id=product.pk).first()

        if stock is None:
            raise ValueError('This product is out of stock.')

        available_quantity = stock.available_quantity

        current_quantity = self.cart.get(
            product_id,
            {},
        ).get('quantity', 0)

        if override_quantity:
            new_quantity = quantity
        else:
            new_quantity = current_quantity + quantity

        if new_quantity < 1:
            raise ValueError('Quantity must be at least 1.')

        if new_quantity > available_quantity:
            raise ValueError(
                f'Only {available_quantity} units are available.'
            )

        self.cart[product_id] = {
            'quantity': new_quantity,
        }

        self.save()

    def update(self, product, quantity):
        self.add(
            product,
            quantity=quantity,
            override_quantity=True,
        )

    def remove(self, product):
        product_id = str(product.id)

        if product_id in self.cart:
            del self.cart[product_id]
            self.save()

    def clear(self):
        self.session['cart'] = {}
        self.session.modified = True
        self.cart = self.session['cart']

    def save(self):
        self.session.modified = True

    @property
    def has_stock_issues(self):
        return any(
            not item['is_available']
            for item in self
        )

    def __iter__(self):
        product_ids = list(self.cart.keys())

        products = Product.objects.filter(
            id__in=product_ids,
            is_active=True,
        ).select_related(
            'brand',
        ).prefetch_related(
            'translations',
            'images',
            'stock',
        )

        available_products = {
            str(product.pk): product
            for product in products
        }

        stale_product_ids = (
            set(product_ids) - set(available_products)
        )

        for product_id in stale_product_ids:
            del self.cart[product_id]

        if stale_product_ids:
            self.save()

        for product in available_products.values():
            item = self.cart[str(product.id)].copy()

            try:
                available_quantity = product.stock.available_quantity
            except Stock.DoesNotExist:
                available_quantity = 0

            item['product'] = product
            item['price'] = (
                product.sale_price
                if product.sale_price is not None
                else product.price
            )
            item['total_price'] = (
                item['price'] * item['quantity']
            )
            item['available_quantity'] = available_quantity
            item['is_available'] = (
                available_quantity >= item['quantity']
                and available_quantity > 0
            )

            yield item

    def __len__(self):
        return sum(
            item['quantity']
            for item in self
        )

    def get_total_price(self):
        return sum(
            (item['total_price'] for item in self),
            Decimal('0.00'),
        )
