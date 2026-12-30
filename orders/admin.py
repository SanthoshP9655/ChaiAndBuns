from django.contrib import admin

from .models import Coupon, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'size', 'add_ons_summary', 'unit_price', 'quantity', 'line_total')


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_type', 'discount_value', 'min_order_amount', 'valid_until', 'times_used', 'is_active')
    list_filter = ('discount_type', 'is_active')
    list_editable = ('is_active',)
    search_fields = ('code', 'description')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'full_name', 'phone', 'fulfillment_type', 'payment_method', 'payment_status', 'status', 'total_amount', 'created_at')
    list_filter = ('status', 'fulfillment_type', 'payment_method', 'payment_status', 'created_at')
    search_fields = ('order_number', 'full_name', 'phone', 'email')
    readonly_fields = ('order_number', 'subtotal', 'discount_amount', 'delivery_fee', 'total_amount', 'created_at', 'updated_at')
    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'product_name', 'size', 'quantity', 'unit_price', 'line_total')
    search_fields = ('order__order_number', 'product_name')
