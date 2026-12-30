"""
Database models for the CHAI & BUNS menu app.

Contains:
- Category: Groups products (Tea, Coffee, Snacks, Burgers, Combos)
- ProductAddOn: Optional extras customers can add (Extra Cheese, Ginger Shot)
- Product: Individual food/drink items shown on the menu
"""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg
from django.urls import reverse
from django.utils.text import slugify


def validate_image_size(image):
    """Allow image uploads up to 5 MB."""
    max_bytes = 5 * 1024 * 1024
    if image and image.size > max_bytes:
        raise ValidationError('Image file size must be 5 MB or smaller.')


IMAGE_VALIDATORS = [
    FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp']),
    validate_image_size,
]


class TimeStampedModel(models.Model):
    """Reusable base class that tracks when a record is created and updated."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    """Menu category such as Tea, Coffee, Snacks, Burgers, or Combos."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(
        upload_to='categories/',
        blank=True,
        null=True,
        validators=IMAGE_VALIDATORS,
    )
    display_order = models.PositiveIntegerField(
        default=0,
        help_text='Lower numbers appear first on the website.',
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Category.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductAddOn(TimeStampedModel):
    """Optional paid add-on that can be attached to many products."""

    name = models.CharField(max_length=80, unique=True)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text='Extra price in Indian Rupees (₹).',
    )
    is_veg = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Product Add-on'
        verbose_name_plural = 'Product Add-ons'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} (+₹{self.price})'


class Product(TimeStampedModel):
    """A single food item, beverage, or combo meal sold on CHAI & BUNS."""

    class FoodType(models.TextChoices):
        VEG = 'veg', 'Veg'
        EGG = 'egg', 'Egg'
        NON_VEG = 'non_veg', 'Non-Veg'

    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='products',
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    short_description = models.CharField(
        max_length=220,
        blank=True,
        help_text='Brief 1-line description shown on product cards.',
    )
    description = models.TextField(blank=True)

    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Regular price in Indian Rupees (₹).',
    )
    discount_price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Optional offer price. Must be lower than the regular price.',
    )

    image = models.ImageField(
        upload_to='products/',
        blank=True,
        null=True,
        validators=IMAGE_VALIDATORS,
    )
    food_type = models.CharField(
        max_length=10,
        choices=FoodType.choices,
        default=FoodType.VEG,
    )

    # Size customization (for drinks, fries, etc.)
    has_sizes = models.BooleanField(
        default=False,
        help_text='Enable Regular / Medium / Large size selection.',
    )
    medium_extra_price = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    large_extra_price = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )

    add_ons = models.ManyToManyField(
        ProductAddOn,
        blank=True,
        related_name='products',
        help_text='Optional add-ons customers can choose for this item.',
    )

    # Badges & visibility flags
    is_bestseller = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_combo = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    prep_time_minutes = models.PositiveSmallIntegerField(default=10)

    class Meta:
        verbose_name = 'Product'
        verbose_name_plural = 'Products'
        ordering = ['category__display_order', 'name']
        indexes = [
            models.Index(fields=['is_available', 'is_bestseller']),
            models.Index(fields=['food_type']),
        ]

    def clean(self):
        super().clean()
        if self.discount_price is not None and self.price is not None:
            if self.discount_price >= self.price:
                raise ValidationError({
                    'discount_price': 'Discount price must be lower than the regular price.'
                })

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Product.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def has_discount(self) -> bool:
        return self.discount_price is not None and self.discount_price < self.price

    @property
    def effective_price(self) -> Decimal:
        """Price customers actually pay before size/add-ons."""
        if self.has_discount:
            return self.discount_price
        return self.price

    @property
    def discount_percent(self) -> int:
        if not self.has_discount or self.price <= 0:
            return 0
        saved = self.price - self.discount_price
        return int(round((saved / self.price) * 100))

    def get_size_options(self) -> list[dict]:
        """Return available size choices with server-side extra prices."""
        if not self.has_sizes:
            return []
        return [
            {'code': 'regular', 'label': 'Regular', 'extra': Decimal('0.00')},
            {'code': 'medium', 'label': 'Medium', 'extra': self.medium_extra_price},
            {'code': 'large', 'label': 'Large', 'extra': self.large_extra_price},
        ]

    @property
    def average_rating(self) -> float:
        avg = self.reviews.filter(is_approved=True).aggregate(avg=Avg('rating'))['avg']
        return round(avg, 1) if avg else 0.0

    @property
    def review_count(self) -> int:
        return self.reviews.filter(is_approved=True).count()

    def get_absolute_url(self):
        return reverse('menu:product_detail', kwargs={'slug': self.slug})

    def __str__(self):
        return f'{self.name} (₹{self.effective_price})'


class Review(TimeStampedModel):
    """Customer rating and review for a menu product."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(max_length=600)
    is_approved = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Review'
        verbose_name_plural = 'Reviews'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'user'],
                name='unique_review_per_user_product',
            )
        ]

    def __str__(self):
        return f'{self.rating}★ {self.product.name} by {self.user.username}'


class WishlistItem(TimeStampedModel):
    """Optional wishlist so logged-in customers can save favorite items."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='wishlist_items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='wishlisted_by',
    )

    class Meta:
        verbose_name = 'Wishlist Item'
        verbose_name_plural = 'Wishlist Items'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_wishlist_per_user_product',
            )
        ]

    def __str__(self):
        return f'{self.user.username} ♥ {self.product.name}'
