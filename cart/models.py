"""
Database models for persistent shopping carts (supports both guests and users).
"""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from menu.models import Product, ProductAddOn, TimeStampedModel
from orders.models import Coupon


class Cart(TimeStampedModel):
    """One cart per logged-in user or guest browser session."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='cart',
    )
    session_key = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        unique=True,
    )
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='carts',
    )

    class Meta:
        verbose_name = 'Cart'
        verbose_name_plural = 'Carts'

    @property
    def total_items(self) -> int:
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self) -> Decimal:
        total = sum((item.line_total for item in self.items.select_related('product').prefetch_related('add_ons')), Decimal('0.00'))
        return total.quantize(Decimal('0.01'))

    @property
    def discount_amount(self) -> Decimal:
        if not self.coupon:
            return Decimal('0.00')
        return self.coupon.calculate_discount(self.subtotal)

    def get_delivery_fee(self, fulfillment_type: str = 'delivery') -> Decimal:
        if fulfillment_type == 'pickup' or self.subtotal == Decimal('0.00'):
            return Decimal('0.00')
        if self.subtotal >= settings.FREE_DELIVERY_THRESHOLD:
            return Decimal('0.00')
        return settings.DELIVERY_FEE

    def get_final_total(self, fulfillment_type: str = 'delivery') -> Decimal:
        total = self.subtotal - self.discount_amount + self.get_delivery_fee(fulfillment_type)
        return max(total, Decimal('0.00')).quantize(Decimal('0.01'))

    def clear(self):
        self.items.all().delete()
        self.coupon = None
        self.save(update_fields=['coupon', 'updated_at'])

    def __str__(self):
        owner = self.user.username if self.user else f'guest:{self.session_key}'
        return f'Cart ({owner}) - {self.total_items} item(s)'


class CartItem(TimeStampedModel):
    """Single customized item inside a Cart."""

    SIZE_CHOICES = [
        ('regular', 'Regular'),
        ('medium', 'Medium'),
        ('large', 'Large'),
    ]

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='cart_items',
    )
    size = models.CharField(
        max_length=12,
        choices=SIZE_CHOICES,
        blank=True,
        default='',
    )
    add_ons = models.ManyToManyField(
        ProductAddOn,
        blank=True,
        related_name='cart_items',
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    special_instructions = models.CharField(max_length=250, blank=True)

    class Meta:
        verbose_name = 'Cart Item'
        verbose_name_plural = 'Cart Items'
        ordering = ['created_at']

    @property
    def size_extra_price(self) -> Decimal:
        if not self.product.has_sizes:
            return Decimal('0.00')
        if self.size == 'medium':
            return self.product.medium_extra_price
        if self.size == 'large':
            return self.product.large_extra_price
        return Decimal('0.00')

    @property
    def add_ons_total(self) -> Decimal:
        return sum((addon.price for addon in self.add_ons.all()), Decimal('0.00'))

    @property
    def unit_price(self) -> Decimal:
        return (self.product.effective_price + self.size_extra_price + self.add_ons_total).quantize(Decimal('0.01'))

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal('0.01'))

    @property
    def add_ons_summary(self) -> str:
        return ', '.join(addon.name for addon in self.add_ons.all())

    def __str__(self):
        return f'{self.quantity}x {self.product.name}'
