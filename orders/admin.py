from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    show_change_link = False

    fields = (
        'product_name',
        'product_sku',
        'product',
        'price',
        'quantity',
        'total_price',
    )

    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'status',
        'recipient_name',
        'city',
        'subtotal',
        'discount_amount',
        'shipping_cost',
        'total',
        'created_at',
    )

    list_filter = (
        'status',
        'country',
        'created_at',
        'updated_at',
    )

    search_fields = (
        'id',
        'user__email',
        'user__username',
        'email',
        'recipient_name',
        'phone_number',
        'coupon_code',
        'items__product_name',
        'items__product_sku',
    )

    readonly_fields = (
        'user',
        'status',
        'email',
        'recipient_name',
        'phone_number',
        'address_line_1',
        'address_line_2',
        'city',
        'postal_code',
        'country',
        'delivery_instructions',
        'subtotal',
        'discount_amount',
        'coupon',
        'coupon_code',
        'shipping_cost',
        'total',
        'created_at',
        'updated_at',
    )

    fieldsets = (
        ('Order information', {
            'fields': (
                'user',
                'status',
                'created_at',
                'updated_at',
            ),
        }),
        ('Customer information', {
            'fields': (
                'email',
                'recipient_name',
                'phone_number',
            ),
        }),
        ('Delivery address', {
            'fields': (
                'address_line_1',
                'address_line_2',
                'city',
                'postal_code',
                'country',
                'delivery_instructions',
            ),
        }),
        ('Pricing', {
            'fields': (
                'subtotal',
                'coupon',
                'coupon_code',
                'discount_amount',
                'shipping_cost',
                'total',
            ),
        }),
    )

    inlines = (OrderItemInline,)

    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    list_per_page = 25

    list_select_related = ('user',)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
