"""Global template context variables available on every CHAI & BUNS page."""

from django.conf import settings

from cart.utils import get_cart_for_request
from menu.models import Category, WishlistItem


def store_context(request):
    cart = get_cart_for_request(request, create=False)
    cart_count = cart.total_items if cart else 0
    wishlist_count = 0
    wishlist_product_ids = set()

    if request.user.is_authenticated:
        wishlist_qs = WishlistItem.objects.filter(user=request.user)
        wishlist_product_ids = set(wishlist_qs.values_list('product_id', flat=True))
        wishlist_count = len(wishlist_product_ids)

    return {
        'STORE_NAME': settings.STORE_NAME,
        'STORE_TAGLINE': settings.STORE_TAGLINE,
        'CURRENCY': settings.STORE_CURRENCY_SYMBOL,
        'DELIVERY_FEE': settings.DELIVERY_FEE,
        'FREE_DELIVERY_THRESHOLD': settings.FREE_DELIVERY_THRESHOLD,
        'nav_categories': Category.objects.filter(is_active=True)[:6],
        'cart_count': cart_count,
        'wishlist_count': wishlist_count,
        'wishlist_product_ids': wishlist_product_ids,
    }

