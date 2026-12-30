"""Utility helpers for retrieving and merging guest/user carts."""

from django.db import transaction

from cart.models import Cart, CartItem


def ensure_session_key(request) -> str:
    """Guarantee the request has a saved Django session key."""
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def get_cart_for_request(request, create: bool = True) -> Cart | None:
    """Return the active Cart for a logged-in user or guest session."""
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if not cart and create:
            cart = Cart.objects.create(user=request.user)
        return cart

    session_key = request.session.session_key
    if not session_key:
        if not create:
            return None
        session_key = ensure_session_key(request)
    cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
    if not cart and create:
        cart = Cart.objects.create(session_key=session_key)
    return cart


@transaction.atomic
def merge_guest_cart_into_user(request, user):
    """Preserve items a guest added before logging in or registering."""
    session_key = request.session.session_key
    if not session_key:
        return
    guest_cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
    if not guest_cart or not guest_cart.items.exists():
        return

    user_cart, _ = Cart.objects.get_or_create(user=user)
    for g_item in guest_cart.items.prefetch_related('add_ons'):
        addon_ids = sorted(g_item.add_ons.values_list('id', flat=True))
        matched = None
        for u_item in user_cart.items.filter(
            product=g_item.product,
            size=g_item.size,
            special_instructions=g_item.special_instructions,
        ).prefetch_related('add_ons'):
            if sorted(u_item.add_ons.values_list('id', flat=True)) == addon_ids:
                matched = u_item
                break
        if matched:
            matched.quantity += g_item.quantity
            matched.save(update_fields=['quantity', 'updated_at'])
        else:
            new_item = CartItem.objects.create(
                cart=user_cart,
                product=g_item.product,
                size=g_item.size,
                quantity=g_item.quantity,
                special_instructions=g_item.special_instructions,
            )
            if addon_ids:
                new_item.add_ons.set(addon_ids)

    if guest_cart.coupon and not user_cart.coupon:
        user_cart.coupon = guest_cart.coupon
        user_cart.save(update_fields=['coupon', 'updated_at'])

    guest_cart.delete()


def find_matching_cart_item(cart: Cart, product, size: str, addon_ids: list[int], instructions: str):
    """Locate an existing cart item with identical customization."""
    target_addons = sorted(addon_ids)
    candidates = cart.items.filter(
        product=product,
        size=size,
        special_instructions=instructions,
    ).prefetch_related('add_ons')
    for item in candidates:
        if sorted(item.add_ons.values_list('id', flat=True)) == target_addons:
            return item
    return None

