from django.contrib import admin
from .models import Stock, StockMovement


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = (
        'product',
        'quantity',
        'reserved_quantity',
        'available_quantity',
        'reorder_threshold',
        'updated_at',
    )
    search_fields = ('product__sku',)
    list_filter = ('updated_at',)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        'product',
        'movement_type',
        'quantity_change',
        'quantity_before',
        'quantity_after',
        'created_by',
        'created_at',
    )
    list_filter = ('movement_type', 'created_at')
    search_fields = ('product__sku', 'reason')
    readonly_fields = ('created_at',)
