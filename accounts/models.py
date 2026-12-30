"""
Database models for customer accounts, profiles, and saved addresses.
"""

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from menu.models import IMAGE_VALIDATORS, TimeStampedModel


phone_validator = RegexValidator(
    regex=r'^[6-9]\d{9}$|^\+?[0-9]{10,13}$',
    message='Enter a valid mobile number (e.g., 9876543210).',
)


class CustomerProfile(TimeStampedModel):
    """Extends Django's built-in User with café customer details."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    phone = models.CharField(
        max_length=15,
        blank=True,
        validators=[phone_validator],
    )
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        validators=IMAGE_VALIDATORS,
    )
    date_of_birth = models.DateField(blank=True, null=True)
    favorite_order_note = models.CharField(
        max_length=200,
        blank=True,
        help_text='Default preference, e.g., Less sugar, extra ginger.',
    )

    class Meta:
        verbose_name = 'Customer Profile'
        verbose_name_plural = 'Customer Profiles'

    def __str__(self):
        return f'Profile of {self.user.get_full_name() or self.user.username}'


class Address(TimeStampedModel):
    """Saved delivery addresses for logged-in customers."""

    class Label(models.TextChoices):
        HOME = 'home', 'Home'
        OFFICE = 'office', 'Office'
        HOSTEL = 'hostel', 'Hostel / PG'
        OTHER = 'other', 'Other'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='addresses',
    )
    label = models.CharField(max_length=15, choices=Label.choices, default=Label.HOME)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, validators=[phone_validator])
    street_address = models.TextField()
    landmark = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=80, default='Bengaluru')
    pincode = models.CharField(
        max_length=6,
        validators=[RegexValidator(r'^\d{6}$', 'Enter a valid 6-digit pincode.')],
    )
    is_default = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Address'
        verbose_name_plural = 'Addresses'
        ordering = ['-is_default', '-updated_at']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(is_default=False)

    def format_one_line(self) -> str:
        parts = [self.street_address.strip()]
        if self.landmark:
            parts.append(f'Near {self.landmark.strip()}')
        parts.append(f'{self.city.strip()} - {self.pincode}')
        return ', '.join(parts)

    def __str__(self):
        return f'{self.get_label_display()} - {self.full_name} ({self.pincode})'
