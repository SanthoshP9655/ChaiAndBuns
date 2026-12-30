"""
Database models for coupons, orders, and immutable order item snapshots.
"""

from decimal import Decimal
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from menu.models import Product, TimeStampedModel


class Coupon(TimeStampedModel):
    """Discount coupon supporting percentage or fixed ₹ discounts."""

    class DiscountType(models.TextChoices):
        PERCENTAGE = 'percentage', 'Percentage (%)'
        FIXED = 'fixed', 'Fixed Amount (₹)'

    code = models.CharField(max_length=30, unique=True)
    description = models.CharField(max_length=200, blank=True)
    discount_type = models.CharField(
        max_length=12,
        choices=DiscountType.choices,
        default=DiscountType.PERCENTAGE,
    )
    discount_value = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    min_order_amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    max_discount_amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Optional cap for percentage discounts (e.g., max ₹100 off).',
    )
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField()
    usage_limit = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text='Leave blank for unlimited uses.',
    )
    times_used = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Coupon'
        verbose_name_plural = 'Coupons'
        ordering = ['-created_at']

    def clean(self):
        super().clean()
        if self.code:
            self.code = self.code.strip().upper()
        if self.discount_type == self.DiscountType.PERCENTAGE and self.discount_value > 100:
            raise ValidationError({'discount_value': 'Percentage discount cannot exceed 100%.'})
        if self.valid_until and self.valid_from and self.valid_until <= self.valid_from:
            raise ValidationError({'valid_until': 'Expiry date must be after the start date.'})

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def is_valid_for_subtotal(self, subtotal: Decimal) -> tuple[bool, str]:
        """Return (is_valid, reason_message) for a given cart subtotal."""
        now = timezone.now()
        if not self.is_active:
            return False, 'This coupon is currently inactive.'
        if now < self.valid_from:
            return False, 'This coupon is not active yet.'
        if now > self.valid_until:
            return False, 'This coupon has expired.'
        if self.usage_limit is not None and self.times_used >= self.usage_limit:
            return False, 'This coupon has reached its maximum usage limit.'
        if subtotal < self.min_order_amount:
            return (
                False,
                f'Minimum order of ₹{self.min_order_amount:.0f} required for {self.code}.',
            )
        return True, f'Coupon {self.code} applied!'

    def calculate_discount(self, subtotal: Decimal) -> Decimal:
        """Compute exact server-side discount amount in ₹."""
        is_ok, _ = self.is_valid_for_subtotal(subtotal)
        if not is_ok:
            return Decimal('0.00')
        if self.discount_type == self.DiscountType.PERCENTAGE:
            discount = (subtotal * self.discount_value) / Decimal('100')
            if self.max_discount_amount is not None:
                discount = min(discount, self.max_discount_amount)
        else:
            discount = self.discount_value
        return min(discount, subtotal).quantize(Decimal('0.01'))

    def __str__(self):
        suffix = '%' if self.discount_type == self.DiscountType.PERCENTAGE else '₹'
        return f'{self.code} ({self.discount_value}{suffix} off)'


def generate_order_number() -> str:
    """Create a short, unique, readable order number like CB-261229-4F9A."""
    date_part = timezone.localtime().strftime('%y%m%d')
    rand_part = uuid.uuid4().hex[:4].upper()
    return f'CB-{date_part}-{rand_part}'


class Order(TimeStampedModel):
    """Represents a placed customer order with server-calculated totals."""

    class Status(models.TextChoices):
        PLACED = 'placed', 'Order Placed'
        CONFIRMED = 'confirmed', 'Order Confirmed'
        PREPARING = 'preparing', 'Preparing Your Food'
        READY = 'ready', 'Ready for Pickup / Out for Delivery'
        COMPLETED = 'completed', 'Delivered / Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    class FulfillmentType(models.TextChoices):
        DELIVERY = 'delivery', 'Home Delivery'
        PICKUP = 'pickup', 'Shop Pickup'

    class PaymentMethod(models.TextChoices):
        COD = 'cod', 'Cash on Delivery'
        PAY_AT_SHOP = 'pay_at_shop', 'Pay at Shop'
        UPI = 'upi', 'UPI (Pay on Confirmation)'

    class PaymentStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PAID = 'paid', 'Paid'
        FAILED = 'failed', 'Failed'
        REFUNDED = 'refunded', 'Refunded'

    order_number = models.CharField(
        max_length=24,
        unique=True,
        editable=False,
        default=generate_order_number,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='orders',
    )
    session_key = models.CharField(max_length=64, blank=True, db_index=True)

    # Customer contact snapshot
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15)
    email = models.EmailField()

    # Delivery details
    fulfillment_type = models.CharField(
        max_length=12,
        choices=FulfillmentType.choices,
        default=FulfillmentType.DELIVERY,
    )
    address = models.TextField(blank=True)
    landmark = models.CharField(max_length=150, blank=True)
    special_instructions = models.TextField(blank=True)

    # Payment & status
    payment_method = models.CharField(
        max_length=15,
        choices=PaymentMethod.choices,
        default=PaymentMethod.COD,
    )
    payment_status = models.CharField(
        max_length=12,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
    )
    upi_reference = models.CharField(max_length=80, blank=True)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PLACED,
        db_index=True,
    )

    # Pricing snapshot (always computed server-side)
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='orders',
    )
    coupon_code = models.CharField(max_length=30, blank=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    # Status timestamps for visual timeline
    confirmed_at = models.DateTimeField(blank=True, null=True)
    preparing_at = models.DateTimeField(blank=True, null=True)
    ready_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    cancelled_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = 'Order'
        verbose_name_plural = 'Orders'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order_number']),
            models.Index(fields=['status', '-created_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.order_number:
            candidate = generate_order_number()
            while Order.objects.filter(order_number=candidate).exists():
                candidate = generate_order_number()
            self.order_number = candidate
        super().save(*args, **kwargs)

    @property
    def status_step_index(self) -> int:
        """Return 0..4 index for the 5-step tracking progress bar, or -1 if cancelled."""
        order_flow = [
            self.Status.PLACED,
            self.Status.CONFIRMED,
            self.Status.PREPARING,
            self.Status.READY,
            self.Status.COMPLETED,
        ]
        if self.status in order_flow:
            return order_flow.index(self.status)
        return -1

    def get_ready_label(self) -> str:
        if self.fulfillment_type == self.FulfillmentType.PICKUP:
            return 'Ready for Pickup'
        return 'Out for Delivery'

    def get_completed_label(self) -> str:
        if self.fulfillment_type == self.FulfillmentType.PICKUP:
            return 'Picked Up'
        return 'Delivered'

    def update_status(self, new_status: str):
        """Update order status and record matching timestamp."""
        now = timezone.now()
        self.status = new_status
        if new_status == self.Status.CONFIRMED and not self.confirmed_at:
            self.confirmed_at = now
        elif new_status == self.Status.PREPARING and not self.preparing_at:
            self.preparing_at = now
        elif new_status == self.Status.READY and not self.ready_at:
            self.ready_at = now
        elif new_status == self.Status.COMPLETED:
            if not self.completed_at:
                self.completed_at = now
            if self.payment_status == self.PaymentStatus.PENDING:
                self.payment_status = self.PaymentStatus.PAID
        elif new_status == self.Status.CANCELLED and not self.cancelled_at:
            self.cancelled_at = now
        self.save()

    def __str__(self):
        return f'{self.order_number} - {self.full_name} (₹{self.total_amount})'


class OrderItem(TimeStampedModel):
    """Immutable price & name snapshot for each line item in an order."""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='order_items',
    )
    product_name = models.CharField(max_length=150)
    size = models.CharField(max_length=20, blank=True)
    add_ons_summary = models.CharField(max_length=300, blank=True)
    special_instructions = models.CharField(max_length=250, blank=True)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = 'Order Item'
        verbose_name_plural = 'Order Items'
        ordering = ['id']

    def save(self, *args, **kwargs):
        self.line_total = (self.unit_price * self.quantity).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.quantity}x {self.product_name} ({self.order.order_number})'
