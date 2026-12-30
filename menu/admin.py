from django.contrib import admin

from .models import Category, Product, ProductAddOn, Review, WishlistItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'display_order', 'is_active', 'created_at')
    list_editable = ('display_order', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)


@admin.register(ProductAddOn)
class ProductAddOnAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'is_veg', 'is_available')
    list_editable = ('price', 'is_available')
    search_fields = ('name',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'food_type', 'price', 'discount_price', 'is_bestseller', 'is_available')
    list_filter = ('category', 'food_type', 'is_bestseller', 'is_featured', 'is_combo', 'is_available')
    list_editable = ('price', 'discount_price', 'is_bestseller', 'is_available')
    search_fields = ('name', 'short_description', 'description')
    prepopulated_fields = {'slug': ('name',)}
    filter_horizontal = ('add_ons',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'is_approved', 'created_at')
    list_filter = ('rating', 'is_approved')
    list_editable = ('is_approved',)
    search_fields = ('product__name', 'user__username', 'comment')


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'created_at')
    search_fields = ('user__username', 'product__name')
