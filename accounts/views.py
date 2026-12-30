from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from cart.models import CartItem
from cart.utils import find_matching_cart_item, get_cart_for_request, merge_guest_cart_into_user
from menu.models import WishlistItem
from orders.models import Order

from .forms import AddressForm, ProfileUpdateForm, RegisterForm, StyledLoginForm, UserUpdateForm
from .models import Address, CustomerProfile


def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:profile')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            profile, _ = CustomerProfile.objects.get_or_create(user=user)
            profile.phone = form.cleaned_data['phone']
            profile.save()
            merge_guest_cart_into_user(request, user)
            login(request, user)
            messages.success(request, f'Welcome to CHAI & BUNS, {user.first_name or user.username}!')
            return redirect('core:home')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('core:home')

    next_url = request.GET.get('next') or request.POST.get('next') or ''
    if request.method == 'POST':
        form = StyledLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            merge_guest_cart_into_user(request, user)
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            if user.is_staff:
                return redirect('dashboard:overview')
            return redirect('core:home')
    else:
        form = StyledLoginForm()
    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out safely.')
    return redirect('core:home')


@login_required
def profile_view(request):
    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('accounts:profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    recent_orders = Order.objects.filter(user=request.user)[:5]
    addresses = Address.objects.filter(user=request.user)
    return render(request, 'accounts/profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
        'recent_orders': recent_orders,
        'addresses': addresses,
    })


@login_required
def address_list_view(request):
    addresses = Address.objects.filter(user=request.user)
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            addr = form.save(commit=False)
            addr.user = request.user
            addr.save()
            messages.success(request, 'Address saved!')
            return redirect('accounts:addresses')
    else:
        form = AddressForm(initial={'full_name': request.user.get_full_name()})
    return render(request, 'accounts/addresses.html', {'addresses': addresses, 'form': form})


@login_required
def address_edit_view(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, 'Address updated!')
            return redirect('accounts:addresses')
    else:
        form = AddressForm(instance=address)
    return render(request, 'accounts/address_edit.html', {'form': form, 'address': address})


@login_required
@require_POST
def address_delete_view(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.delete()
    messages.info(request, 'Address removed.')
    return redirect('accounts:addresses')


@login_required
def my_orders_view(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    return render(request, 'accounts/my_orders.html', {'orders': orders})


@login_required
@require_POST
def reorder_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), order_number=order_number, user=request.user)
    cart = get_cart_for_request(request, create=True)
    added = 0
    for item in order.items.all():
        if item.product and item.product.is_available:
            existing = find_matching_cart_item(cart, item.product, item.size or ('regular' if item.product.has_sizes else ''), [], item.special_instructions)
            if existing:
                existing.quantity = min(50, existing.quantity + item.quantity)
                existing.save(update_fields=['quantity', 'updated_at'])
            else:
                CartItem.objects.create(
                    cart=cart,
                    product=item.product,
                    size=item.size or ('regular' if item.product.has_sizes else ''),
                    quantity=item.quantity,
                    special_instructions=item.special_instructions,
                )
            added += item.quantity
    if added:
        messages.success(request, f'Added {added} item(s) from order {order.order_number} back to your cart!')
        return redirect('cart:detail')
    messages.warning(request, 'Items from that order are currently unavailable.')
    return redirect('menu:menu_list')


@login_required
def wishlist_view(request):
    wishlist_items = WishlistItem.objects.filter(user=request.user).select_related('product', 'product__category')
    return render(request, 'accounts/wishlist.html', {'wishlist_items': wishlist_items})
