from django.contrib import admin

from .models import Address, CustomerProfile


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'updated_at')
    search_fields = ('user__username', 'user__email', 'phone')


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'full_name', 'phone', 'city', 'pincode', 'is_default')
    list_filter = ('label', 'city', 'is_default')
    search_fields = ('user__username', 'full_name', 'phone', 'pincode')
