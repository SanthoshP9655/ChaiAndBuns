from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from menu.models import Product
from orders.models import Coupon

from .models import CartItem
from .utils import find_matching_cart_item, get_cart_for_request


def _cart_summary_payload(cart, fulfillment_type='delivery'):
    subtotal = cart.subtotal
    discount = cart.discount_amount
    delivery = cart.get_delivery_fee(fulfillment_type)
    total = cart.get_final_total(fulfillment_type)
    return {
        'cart_count': cart.total_items,
        'subtotal': f'{subtotal:.2f}',
        'discount': f'{discount:.2f}',
        'delivery_fee': f'{delivery:.2f}',
        'total': f'{total:.2f}',
        'coupon_code': cart.coupon.code if cart.coupon else '',
    }


def cart_detail(request):
    cart = get_cart_for_request(request, create=True)
    items = cart.items.select_related('product', 'product__category').prefetch_related('add_ons')

    # Re-validate coupon if subtotal dropped below minimum
    coupon_error = ''
    if cart.coupon:
        is_valid, reason = cart.coupon.is_valid_for_subtotal(cart.subtotal)
        if not is_valid:
            coupon_error = reason
            cart.coupon = None
            cart.save(update_fields=['coupon', 'updated_at'])

    available_coupons = Coupon.objects.filter(is_active=True)[:4]
    amount_for_free_delivery = max(settings.FREE_DELIVERY_THRESHOLD - cart.subtotal, 0)

    return render(request, 'cart/cart_detail.html', {
        'cart': cart,
        'items': items,
        'coupon_error': coupon_error,
        'available_coupons': available_coupons,
        'delivery_fee': cart.get_delivery_fee('delivery'),
        'final_total': cart.get_final_total('delivery'),
        'amount_for_free_delivery': amount_for_free_delivery,
    })


@require_POST
def add_to_cart(request):
    product_id = request.POST.get('product_id')
    product = get_object_or_404(Product, pk=product_id)

    if not product.is_available:
        msg = f'{product.name} is currently unavailable.'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'message': msg}, status=400)
        messages.error(request, msg)
        return redirect(request.META.get('HTTP_REFERER', 'menu:menu_list'))

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, min(25, quantity))

    raw_size = request.POST.get('size', '').strip().lower()
    if product.has_sizes:
        size = raw_size if raw_size in ('regular', 'medium', 'large') else 'regular'
    else:
        size = ''

    # Validate add-ons belong to this product and are available
    requested_addon_ids = request.POST.getlist('add_ons')
    valid_addons = list(
        product.add_ons.filter(id__in=requested_addon_ids, is_available=True)
    )
    addon_ids = [a.id for a in valid_addons]

    instructions = request.POST.get('special_instructions', '').strip()[:250]

    cart = get_cart_for_request(request, create=True)
    existing = find_matching_cart_item(cart, product, size, addon_ids, instructions)
    if existing:
        existing.quantity = min(50, existing.quantity + quantity)
        existing.save(update_fields=['quantity', 'updated_at'])
    else:
        new_item = CartItem.objects.create(
            cart=cart,
            product=product,
            size=size,
            quantity=quantity,
            special_instructions=instructions,
        )
        if valid_addons:
            new_item.add_ons.set(valid_addons)

    msg = f'Added {quantity}× {product.name} to your cart!'
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'message': msg, **_cart_summary_payload(cart)})

    messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'cart:detail'))


@require_POST
def update_cart_item(request, item_id):
    cart = get_cart_for_request(request, create=False)
    if not cart:
        return JsonResponse({'ok': False, 'message': 'Cart not found.'}, status=404)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)

    action = request.POST.get('action', '')
    if action == 'inc':
        item.quantity = min(50, item.quantity + 1)
        item.save(update_fields=['quantity', 'updated_at'])
    elif action == 'dec':
        if item.quantity <= 1:
            item.delete()
        else:
            item.quantity -= 1
            item.save(update_fields=['quantity', 'updated_at'])
    else:
        try:
            qty = int(request.POST.get('quantity', item.quantity))
        except (TypeError, ValueError):
            qty = item.quantity
        if qty <= 0:
            item.delete()
        else:
            item.quantity = min(50, qty)
            item.save(update_fields=['quantity', 'updated_at'])

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        still_exists = CartItem.objects.filter(pk=item_id, cart=cart).first()
        return JsonResponse({
            'ok': True,
            'removed': still_exists is None,
            'item_qty': still_exists.quantity if still_exists else 0,
            'line_total': f'{still_exists.line_total:.2f}' if still_exists else '0.00',
            **_cart_summary_payload(cart),
        })
    return redirect('cart:detail')


@require_POST
def remove_cart_item(request, item_id):
    cart = get_cart_for_request(request, create=False)
    if cart:
        item = get_object_or_404(CartItem, pk=item_id, cart=cart)
        name = item.product.name
        item.delete()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'ok': True,
                'message': f'Removed {name} from cart.',
                **_cart_summary_payload(cart),
            })
        messages.info(request, f'Removed {name} from your cart.')
    return redirect('cart:detail')


@require_POST
def apply_coupon(request):
    cart = get_cart_for_request(request, create=True)
    code = request.POST.get('code', '').strip().upper()
    if not code:
        messages.error(request, 'Please enter a coupon code.')
        return redirect('cart:detail')

    coupon = Coupon.objects.filter(code=code).first()
    if not coupon:
        messages.error(request, f'Coupon "{code}" does not exist.')
        return redirect('cart:detail')

    is_valid, reason = coupon.is_valid_for_subtotal(cart.subtotal)
    if not is_valid:
        messages.error(request, reason)
        return redirect('cart:detail')

    cart.coupon = coupon
    cart.save(update_fields=['coupon', 'updated_at'])
    messages.success(request, reason)
    return redirect('cart:detail')


@require_POST
def remove_coupon(request):
    cart = get_cart_for_request(request, create=False)
    if cart and cart.coupon:
        cart.coupon = None
        cart.save(update_fields=['coupon', 'updated_at'])
        messages.info(request, 'Coupon removed.')
    return redirect('cart:detail')
