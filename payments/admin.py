from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'order',
        'amount',
        'currency',
        'status',
        'created_at',
        'paid_at',
    )

    list_filter = (
        'status',
        'currency',
        'created_at',
        'paid_at',
    )

    search_fields = (
        'order__id',
        'stripe_session_id',
        'stripe_payment_intent_id',
        'failure_reason',
    )

    readonly_fields = (
        'order',
        'amount',
        'currency',
        'status',
        'stripe_session_id',
        'stripe_payment_intent_id',
        'failure_reason',
        'created_at',
        'updated_at',
        'paid_at',
    )

    date_hierarchy = 'created_at'
    ordering = ('-created_at',)

    list_per_page = 25

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
