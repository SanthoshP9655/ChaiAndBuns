from django import forms
from django.core.validators import RegexValidator

from .models import Order


phone_validator = RegexValidator(
    regex=r'^[6-9]\d{9}$|^\+?[0-9]{10,13}$',
    message='Enter a valid mobile number (e.g., 9876543210).',
)


class CheckoutForm(forms.ModelForm):
    phone = forms.CharField(
        max_length=15,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '9876543210'}),
    )

    class Meta:
        model = Order
        fields = [
            'full_name', 'phone', 'email',
            'fulfillment_type', 'address', 'landmark',
            'special_instructions', 'payment_method', 'upi_reference',
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
            'fulfillment_type': forms.Select(attrs={'class': 'form-select'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'House/Flat no., street, area, city, pincode'}),
            'landmark': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Near metro station, park, etc.'}),
            'special_instructions': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Less spicy, extra napkins, ring doorbell...'}),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'upi_reference': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional UPI Transaction / Ref ID'}),
        }

    def clean(self):
        cleaned = super().clean()
        fulfillment = cleaned.get('fulfillment_type')
        address = (cleaned.get('address') or '').strip()
        if fulfillment == Order.FulfillmentType.DELIVERY and len(address) < 8:
            self.add_error('address', 'Please enter your complete delivery address.')
        return cleaned

