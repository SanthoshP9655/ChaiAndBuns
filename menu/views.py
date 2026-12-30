from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Category, Product, Review, WishlistItem


def menu_list(request):
    categories = Category.objects.filter(is_active=True)
    products = (
        Product.objects.select_related('category')
        .prefetch_related('add_ons')
        .annotate(
            avg_rating=Avg('reviews__rating', filter=Q(reviews__is_approved=True)),
            num_reviews=Count('reviews', filter=Q(reviews__is_approved=True)),
        )
    )

    category_slug = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()
    food_type = request.GET.get('food_type', '').strip()
    sort_by = request.GET.get('sort', 'featured').strip()
    only_bestseller = request.GET.get('bestseller', '').strip()

    active_category = None
    if category_slug:
        active_category = Category.objects.filter(slug=category_slug, is_active=True).first()
        if active_category:
            products = products.filter(category=active_category)

    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(short_description__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
        )

    if food_type in ('veg', 'egg', 'non_veg'):
        products = products.filter(food_type=food_type)

    if only_bestseller == '1':
        products = products.filter(is_bestseller=True)

    sort_map = {
        'featured': ('-is_available', '-is_bestseller', 'category__display_order', 'name'),
        'price_low': ('-is_available', 'price'),
        'price_high': ('-is_available', '-price'),
        'rating': ('-is_available', '-avg_rating', '-is_bestseller'),
        'newest': ('-is_available', '-created_at'),
    }
    products = products.order_by(*sort_map.get(sort_by, sort_map['featured']))

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'menu/menu_list.html', {
        'categories': categories,
        'active_category': active_category,
        'page_obj': page_obj,
        'query': query,
        'food_type': food_type,
        'sort_by': sort_by,
        'only_bestseller': only_bestseller,
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related('add_ons'),
        slug=slug,
    )
    reviews = product.reviews.filter(is_approved=True).select_related('user')
    related_products = (
        Product.objects.filter(category=product.category, is_available=True)
        .exclude(pk=product.pk)[:4]
    )
    user_review = None
    if request.user.is_authenticated:
        user_review = reviews.filter(user=request.user).first()

    if request.method == 'POST' and request.user.is_authenticated:
        try:
            rating = int(request.POST.get('rating', 5))
        except (TypeError, ValueError):
            rating = 5
        rating = max(1, min(5, rating))
        comment = request.POST.get('comment', '').strip()[:600]
        if not comment:
            messages.error(request, 'Please write a short review comment.')
        else:
            Review.objects.update_or_create(
                product=product,
                user=request.user,
                defaults={'rating': rating, 'comment': comment, 'is_approved': True},
            )
            messages.success(request, 'Thanks for sharing your review!')
        return redirect('menu:product_detail', slug=product.slug)

    return render(request, 'menu/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'user_review': user_review,
        'related_products': related_products,
        'size_options': product.get_size_options(),
        'add_ons': product.add_ons.filter(is_available=True),
    })


def product_quick_view(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related('add_ons'),
        slug=slug,
    )
    return render(request, 'menu/_product_modal.html', {
        'product': product,
        'size_options': product.get_size_options(),
        'add_ons': product.add_ons.filter(is_available=True),
    })


@require_POST
def toggle_wishlist(request, product_id):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'message': 'Login required.'}, status=401)
    product = get_object_or_404(Product, pk=product_id)
    item, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
    if not created:
        item.delete()
        in_wishlist = False
        msg = f'Removed {product.name} from wishlist.'
    else:
        in_wishlist = True
        msg = f'Saved {product.name} to wishlist!'
    count = WishlistItem.objects.filter(user=request.user).count()
    return JsonResponse({'ok': True, 'in_wishlist': in_wishlist, 'wishlist_count': count, 'message': msg})
