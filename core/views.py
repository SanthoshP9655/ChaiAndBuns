from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from menu.models import Category, Product, Review
from orders.models import Coupon

from .forms import ContactForm


def home(request):
    categories = Category.objects.filter(is_active=True)
    bestsellers = (
        Product.objects.filter(is_available=True, is_bestseller=True)
        .select_related('category')[:8]
    )
    combos = (
        Product.objects.filter(is_available=True, is_combo=True)
        .select_related('category')[:4]
    )
    offers = Coupon.objects.filter(is_active=True).order_by('-discount_value')[:3]
    reviews = (
        Review.objects.filter(is_approved=True)
        .select_related('user', 'product')[:6]
    )
    gallery_products = (
        Product.objects.filter(is_available=True)
        .exclude(image='')
        .exclude(image__isnull=True)
        .select_related('category')[:6]
    )

    if request.method == 'POST' and 'contact_submit' in request.POST:
        contact_form = ContactForm(request.POST)
        if contact_form.is_valid():
            contact_form.save()
            messages.success(request, 'Thank you! Your message has been sent. We will reply shortly.')
            return redirect('core:home')
        messages.error(request, 'Please fix the errors in the contact form below.')
    else:
        contact_form = ContactForm()

    return render(request, 'core/home.html', {
        'categories': categories,
        'bestsellers': bestsellers,
        'combos': combos,
        'offers': offers,
        'reviews': reviews,
        'gallery_products': gallery_products,
        'contact_form': contact_form,
    })


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Message received! Our café team will get back to you soon.')
            return redirect('core:contact')
    else:
        form = ContactForm()
    return render(request, 'core/contact.html', {'form': form})


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('core:sitemap_xml'))
    content = f'User-agent: *\nAllow: /\nDisallow: /dashboard/\nDisallow: /admin/\nSitemap: {sitemap_url}\n'
    return HttpResponse(content, content_type='text/plain')


def sitemap_xml(request):
    static_urls = [
        request.build_absolute_uri(reverse('core:home')),
        request.build_absolute_uri(reverse('menu:menu_list')),
        request.build_absolute_uri(reverse('core:contact')),
    ]
    products = Product.objects.filter(is_available=True)
    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url in static_urls:
        xml_lines.append(f'  <url><loc>{url}</loc></url>')
    for prod in products:
        prod_url = request.build_absolute_uri(prod.get_absolute_url())
        xml_lines.append(f'  <url><loc>{prod_url}</loc></url>')
    xml_lines.append('</urlset>')
    return HttpResponse('\n'.join(xml_lines), content_type='application/xml')


def custom_404(request, exception):
    return render(request, '404.html', status=404)


def custom_500(request):
    return render(request, '500.html', status=500)
