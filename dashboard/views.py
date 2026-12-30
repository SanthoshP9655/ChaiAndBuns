from datetime import timedelta
from decimal import Decimal
import json

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import ContactMessage
from menu.models import Category, Product
from orders.models import Coupon, Order, OrderItem

from .forms import CategoryForm, CouponForm, ProductForm

User = get_user_model()


def staff_required(view_func):
    """Restrict dashboard views exclusively to authenticated staff/admin users."""
    return user_passes_test(
        lambda u: u.is_authenticated and u.is_staff,
        login_url='accounts:login',
    )(view_func)


@staff_required
def overview(request):
    today = timezone.localdate()
    valid_orders = Order.objects.exclude(status=Order.Status.CANCELLED)

    total_orders = Order.objects.count()
    todays_orders = Order.objects.filter(created_at__date=today).count()
    total_revenue = valid_orders.aggregate(s=Sum('total_amount'))['s'] or Decimal('0.00')
    todays_revenue = valid_orders.filter(created_at__date=today).aggregate(s=Sum('total_amount'))['s'] or Decimal('0.00')
    pending_orders = Order.objects.filter(
        status__in=[Order.Status.PLACED, Order.Status.CONFIRMED, Order.Status.PREPARING, Order.Status.READY]
    ).count()
    completed_orders = Order.objects.filter(status=Order.Status.COMPLETED).count()

    # Best-selling products
    top_products = (
        OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
        .values('product_name')
        .annotate(qty=Sum('quantity'), revenue=Sum('line_total'))
        .order_by('-qty')[:6]
    )

    # 7-day sales trend for Chart.js
    chart_labels = []
    chart_revenue = []
    chart_counts = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_qs = valid_orders.filter(created_at__date=day)
        chart_labels.append(day.strftime('%d %b'))
        chart_revenue.append(float(day_qs.aggregate(s=Sum('total_amount'))['s'] or 0))
        chart_counts.append(day_qs.count())

    recent_orders = Order.objects.select_related('user')[:8]
    unread_messages = ContactMessage.objects.filter(is_resolved=False).count()

    return render(request, 'dashboard/overview.html', {
        'total_orders': total_orders,
        'todays_orders': todays_orders,
        'total_revenue': total_revenue,
        'todays_revenue': todays_revenue,
        'pending_orders': pending_orders,
        'completed_orders': completed_orders,
        'total_products': Product.objects.count(),
        'total_customers': User.objects.filter(is_staff=False).count(),
        'unread_messages': unread_messages,
        'top_products': top_products,
        'recent_orders': recent_orders,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_revenue_json': json.dumps(chart_revenue),
        'chart_counts_json': json.dumps(chart_counts),
        'top_names_json': json.dumps([p['product_name'] for p in top_products]),
        'top_qty_json': json.dumps([p['qty'] for p in top_products]),
        'active_tab': 'overview',
    })


# ---------------- Products CRUD ----------------
@staff_required
def product_list(request):
    query = request.GET.get('q', '').strip()
    products = Product.objects.select_related('category')
    if query:
        products = products.filter(Q(name__icontains=query) | Q(category__name__icontains=query))
    return render(request, 'dashboard/products.html', {
        'products': products,
        'query': query,
        'active_tab': 'products',
    })


@staff_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Product "{product.name}" added!')
            return redirect('dashboard:products')
    else:
        form = ProductForm()
    return render(request, 'dashboard/product_form.html', {'form': form, 'title': 'Add New Product', 'active_tab': 'products'})


@staff_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, f'Product "{product.name}" updated!')
            return redirect('dashboard:products')
    else:
        form = ProductForm(instance=product)
    return render(request, 'dashboard/product_form.html', {'form': form, 'title': f'Edit: {product.name}', 'active_tab': 'products'})


@staff_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.info(request, f'Deleted product "{name}".')
    return redirect('dashboard:products')


@staff_required
@require_POST
def product_toggle(request, pk, field):
    product = get_object_or_404(Product, pk=pk)
    if field in ('is_available', 'is_bestseller'):
        setattr(product, field, not getattr(product, field))
        product.save(update_fields=[field, 'updated_at'])
        messages.success(request, f'Updated "{product.name}".')
    return redirect('dashboard:products')


# ---------------- Categories CRUD ----------------
@staff_required
def category_list(request):
    categories = Category.objects.annotate(product_count=Count('products'))
    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f'Category "{cat.name}" created!')
            return redirect('dashboard:categories')
    else:
        form = CategoryForm()
    return render(request, 'dashboard/categories.html', {
        'categories': categories,
        'form': form,
        'active_tab': 'categories',
    })


@staff_required
@require_POST
def category_delete(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    name = cat.name
    cat.delete()
    messages.info(request, f'Deleted category "{name}".')
    return redirect('dashboard:categories')


# ---------------- Orders Management ----------------
@staff_required
def order_list(request):
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()
    orders = Order.objects.prefetch_related('items')
    if status_filter:
        orders = orders.filter(status=status_filter)
    if query:
        orders = orders.filter(
            Q(order_number__icontains=query) | Q(full_name__icontains=query) | Q(phone__icontains=query)
        )
    return render(request, 'dashboard/orders.html', {
        'orders': orders,
        'status_filter': status_filter,
        'query': query,
        'status_choices': Order.Status.choices,
        'active_tab': 'orders',
    })


@staff_required
def order_detail(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items'), order_number=order_number)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        new_payment_status = request.POST.get('payment_status')
        if new_status in dict(Order.Status.choices):
            order.update_status(new_status)
        if new_payment_status in dict(Order.PaymentStatus.choices):
            order.payment_status = new_payment_status
            order.save(update_fields=['payment_status', 'updated_at'])
        messages.success(request, f'Order {order.order_number} updated to "{order.get_status_display()}".')
        return redirect('dashboard:order_detail', order_number=order.order_number)
    return render(request, 'dashboard/order_detail.html', {
        'order': order,
        'status_choices': Order.Status.choices,
        'payment_choices': Order.PaymentStatus.choices,
        'active_tab': 'orders',
    })


# ---------------- Customers Management ----------------
@staff_required
def customer_list(request):
    customers = (
        User.objects.filter(is_staff=False)
        .select_related('profile')
        .annotate(
            order_count=Count('orders'),
            total_spent=Sum('orders__total_amount', filter=~Q(orders__status=Order.Status.CANCELLED)),
        )
        .order_by('-date_joined')
    )
    return render(request, 'dashboard/customers.html', {
        'customers': customers,
        'active_tab': 'customers',
    })


# ---------------- Coupons CRUD ----------------
@staff_required
def coupon_list(request):
    coupons = Coupon.objects.all()
    if request.method == 'POST':
        form = CouponForm(request.POST)
        if form.is_valid():
            coupon = form.save()
            messages.success(request, f'Coupon "{coupon.code}" created!')
            return redirect('dashboard:coupons')
    else:
        now = timezone.localtime()
        form = CouponForm(initial={
            'valid_from': now.strftime('%Y-%m-%dT%H:%M'),
            'valid_until': (now + timedelta(days=30)).strftime('%Y-%m-%dT%H:%M'),
        })
    return render(request, 'dashboard/coupons.html', {
        'coupons': coupons,
        'form': form,
        'active_tab': 'coupons',
    })


@staff_required
@require_POST
def coupon_toggle(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    coupon.is_active = not coupon.is_active
    coupon.save(update_fields=['is_active', 'updated_at'])
    messages.success(request, f'Coupon "{coupon.code}" {"enabled" if coupon.is_active else "disabled"}.')
    return redirect('dashboard:coupons')


@staff_required
@require_POST
def coupon_delete(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    code = coupon.code
    coupon.delete()
    messages.info(request, f'Deleted coupon "{code}".')
    return redirect('dashboard:coupons')


# ---------------- Contact Messages ----------------
@staff_required
def message_list(request):
    contact_messages = ContactMessage.objects.all()
    return render(request, 'dashboard/messages.html', {
        'contact_messages': contact_messages,
        'active_tab': 'messages',
    })


@staff_required
@require_POST
def message_toggle(request, pk):
    msg = get_object_or_404(ContactMessage, pk=pk)
    msg.is_resolved = not msg.is_resolved
    msg.save(update_fields=['is_resolved', 'updated_at'])
    messages.success(request, 'Message status updated.')
    return redirect('dashboard:messages')
