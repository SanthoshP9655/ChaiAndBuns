from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import Address
from cart.utils import ensure_session_key, get_cart_for_request

from .forms import CheckoutForm
from .models import Coupon, Order, OrderItem


def _user_can_view_order(request, order: Order) -> bool:
    """Strict order ownership check — customers can only see their own orders."""
    if request.user.is_staff:
        return True
    if request.user.is_authenticated and order.user_id == request.user.id:
        return True
    session_key = request.session.session_key
    if session_key and order.session_key and order.session_key == session_key:
        return True
    # Allow explicitly verified guest tracking session
    allowed_orders = request.session.get('verified_order_numbers', [])
    return order.order_number in allowed_orders


def checkout(request):
    cart = get_cart_for_request(request, create=False)
    if not cart or not cart.items.exists():
        messages.warning(request, 'Your cart is empty. Add something delicious first!')
        return redirect('menu:menu_list')

    items = list(cart.items.select_related('product').prefetch_related('add_ons'))
    # Remove any items that became unavailable
    unavailable = [i for i in items if not i.product.is_available]
    if unavailable:
        messages.error(request, f'{unavailable[0].product.name} just sold out. Please remove it from your cart.')
        return redirect('cart:detail')

    saved_addresses = Address.objects.filter(user=request.user) if request.user.is_authenticated else Address.objects.none()

    initial = {}
    if request.user.is_authenticated:
        default_addr = saved_addresses.filter(is_default=True).first()
        initial = {
            'full_name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
            'phone': getattr(getattr(request.user, 'profile', None), 'phone', ''),
            'address': default_addr.format_one_line() if default_addr else '',
            'landmark': default_addr.landmark if default_addr else '',
        }

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Recompute EVERY amount strictly on the server
                fresh_cart = get_cart_for_request(request, create=False)
                fresh_items = list(fresh_cart.items.select_related('product').prefetch_related('add_ons'))
                if not fresh_items:
                    messages.warning(request, 'Your cart is empty.')
                    return redirect('menu:menu_list')

                fulfillment = form.cleaned_data['fulfillment_type']
                subtotal = fresh_cart.subtotal

                coupon = None
                discount_amount = subtotal * 0
                coupon_code = ''
                if fresh_cart.coupon:
                    locked_coupon = Coupon.objects.select_for_update().filter(pk=fresh_cart.coupon_id).first()
                    if locked_coupon:
                        is_ok, _ = locked_coupon.is_valid_for_subtotal(subtotal)
                        if is_ok:
                            coupon = locked_coupon
                            coupon_code = locked_coupon.code
                            discount_amount = locked_coupon.calculate_discount(subtotal)
                            Coupon.objects.filter(pk=locked_coupon.pk).update(times_used=F('times_used') + 1)

                delivery_fee = fresh_cart.get_delivery_fee(fulfillment)
                total_amount = max(subtotal - discount_amount + delivery_fee, 0)

                order = form.save(commit=False)
                if request.user.is_authenticated:
                    order.user = request.user
                order.session_key = ensure_session_key(request)
                order.coupon = coupon
                order.coupon_code = coupon_code
                order.subtotal = subtotal
                order.discount_amount = discount_amount
                order.delivery_fee = delivery_fee
                order.total_amount = total_amount
                if fulfillment == Order.FulfillmentType.PICKUP:
                    order.address = 'Shop Pickup — CHAI & BUNS Indiranagar'
                order.save()

                for c_item in fresh_items:
                    OrderItem.objects.create(
                        order=order,
                        product=c_item.product,
                        product_name=c_item.product.name,
                        size=c_item.size,
                        add_ons_summary=c_item.add_ons_summary,
                        special_instructions=c_item.special_instructions,
                        unit_price=c_item.unit_price,
                        quantity=c_item.quantity,
                        line_total=c_item.line_total,
                    )

                fresh_cart.clear()

                verified = request.session.get('verified_order_numbers', [])
                verified.append(order.order_number)
                request.session['verified_order_numbers'] = verified[-20:]

            messages.success(request, f'Order {order.order_number} placed successfully!')
            return redirect('orders:confirmation', order_number=order.order_number)
    else:
        form = CheckoutForm(initial=initial)

    return render(request, 'orders/checkout.html', {
        'form': form,
        'cart': cart,
        'items': items,
        'saved_addresses': saved_addresses,
        'delivery_fee': cart.get_delivery_fee('delivery'),
        'final_total_delivery': cart.get_final_total('delivery'),
        'final_total_pickup': cart.get_final_total('pickup'),
    })


def order_confirmation(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items'), order_number=order_number)
    if not _user_can_view_order(request, order):
        raise Http404('Order not found.')
    return render(request, 'orders/confirmation.html', {'order': order})


def track_order(request, order_number=None):
    # Lookup form for guests or entering an order ID
    if request.method == 'POST':
        num = request.POST.get('order_number', '').strip().upper()
        contact = request.POST.get('contact', '').strip()
        order = Order.objects.filter(order_number=num).first()
        if order and (
            order.phone == contact
            or order.email.lower() == contact.lower()
            or _user_can_view_order(request, order)
        ):
            verified = request.session.get('verified_order_numbers', [])
            if order.order_number not in verified:
                verified.append(order.order_number)
                request.session['verified_order_numbers'] = verified[-20:]
            return redirect('orders:track_detail', order_number=order.order_number)
        messages.error(request, 'No matching order found. Please check your Order ID and phone/email.')
        return render(request, 'orders/track_lookup.html')

    if not order_number:
        return render(request, 'orders/track_lookup.html')

    order = get_object_or_404(Order.objects.prefetch_related('items'), order_number=order_number)
    if not _user_can_view_order(request, order):
        messages.error(request, 'You do not have permission to view that order. Verify with your phone or email below.')
        return render(request, 'orders/track_lookup.html', status=403)

    steps = [
        {'code': 'placed', 'label': 'Order Placed', 'icon': 'fa-receipt', 'time': order.created_at},
        {'code': 'confirmed', 'label': 'Order Confirmed', 'icon': 'fa-circle-check', 'time': order.confirmed_at},
        {'code': 'preparing', 'label': 'Preparing Your Food', 'icon': 'fa-fire-burner', 'time': order.preparing_at},
        {'code': 'ready', 'label': order.get_ready_label(), 'icon': 'fa-motorcycle' if order.fulfillment_type == 'delivery' else 'fa-bag-shopping', 'time': order.ready_at},
        {'code': 'completed', 'label': order.get_completed_label(), 'icon': 'fa-face-smile-beam', 'time': order.completed_at},
    ]

    return render(request, 'orders/track_detail.html', {
        'order': order,
        'steps': steps,
        'current_step': order.status_step_index,
    })


def order_status_api(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if not _user_can_view_order(request, order):
        return JsonResponse({'ok': False, 'message': 'Forbidden'}, status=403)
    return JsonResponse({
        'ok': True,
        'order_number': order.order_number,
        'status': order.status,
        'status_display': order.get_status_display(),
        'step_index': order.status_step_index,
        'payment_status': order.get_payment_status_display(),
    })
