"""Comprehensive end-to-end tests for CHAI & BUNS."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from cart.models import Cart
from core.models import ContactMessage
from menu.models import Category, Product, ProductAddOn, Review, WishlistItem
from orders.models import Coupon, Order

User = get_user_model()


class ChaiAndBunsTestSuite(TestCase):
    def setUp(self):
        self.client = Client()
        self.tea_cat = Category.objects.create(name='Tea', display_order=1)
        self.burger_cat = Category.objects.create(name='Burgers', display_order=2)
        self.addon_cheese = ProductAddOn.objects.create(name='Extra Cheese', price=Decimal('20.00'))

        self.masala_tea = Product.objects.create(
            category=self.tea_cat,
            name='Masala Tea',
            short_description='Spiced kulhad chai',
            price=Decimal('25.00'),
            food_type=Product.FoodType.VEG,
            has_sizes=True,
            medium_extra_price=Decimal('10.00'),
            large_extra_price=Decimal('20.00'),
            is_bestseller=True,
        )
        self.chicken_burger = Product.objects.create(
            category=self.burger_cat,
            name='Chicken Burger',
            short_description='Juicy grilled chicken',
            price=Decimal('129.00'),
            discount_price=Decimal('109.00'),
            food_type=Product.FoodType.NON_VEG,
            is_bestseller=True,
        )
        self.chicken_burger.add_ons.add(self.addon_cheese)

        now = timezone.now()
        self.coupon_pct = Coupon.objects.create(
            code='SAVE20',
            description='20% off above ₹100',
            discount_type=Coupon.DiscountType.PERCENTAGE,
            discount_value=Decimal('20.00'),
            min_order_amount=Decimal('100.00'),
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=10),
        )
        self.expired_coupon = Coupon.objects.create(
            code='OLD10',
            discount_type=Coupon.DiscountType.FIXED,
            discount_value=Decimal('10.00'),
            valid_from=now - timedelta(days=10),
            valid_until=now - timedelta(days=1),
        )

        self.user_a = User.objects.create_user('alice', 'alice@example.com', 'StrongPass@123', first_name='Alice')
        self.user_b = User.objects.create_user('bob', 'bob@example.com', 'StrongPass@123', first_name='Bob')
        self.staff = User.objects.create_user('adminuser', 'admin@example.com', 'AdminPass@123', is_staff=True)

    # ---- Public Pages & SEO ----
    def test_home_contact_seo_and_404(self):
        self.assertEqual(self.client.get(reverse('core:home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:robots_txt')).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:sitemap_xml')).status_code, 200)
        self.assertEqual(self.client.get('/does-not-exist/').status_code, 404)

        resp = self.client.post(reverse('core:contact'), {
            'name': 'Test Guest',
            'email': 'guest@example.com',
            'phone': '9876543210',
            'subject': 'Catering',
            'message': 'Need 50 cups of masala tea.',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)

    # ---- Menu, Search, Filter, Quick View ----
    def test_menu_search_and_filter(self):
        resp = self.client.get(reverse('menu:menu_list'), {'q': 'Masala'})
        self.assertContains(resp, 'Masala Tea')
        self.assertNotContains(resp, 'Chicken Burger')

        resp = self.client.get(reverse('menu:menu_list'), {'food_type': 'non_veg'})
        self.assertContains(resp, 'Chicken Burger')
        self.assertNotContains(resp, 'Masala Tea')

        resp = self.client.get(reverse('menu:quick_view', args=[self.chicken_burger.slug]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Extra Cheese')

    # ---- Authentication & Guest Cart Merge ----
    def test_register_login_and_guest_cart_merge(self):
        # Guest adds Masala Tea (large: 25 + 20 = 45)
        resp = self.client.post(
            reverse('cart:add'),
            {'product_id': self.masala_tea.id, 'quantity': 2, 'size': 'large'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['cart_count'], 2)

        # Register merges guest cart into new user cart
        reg = self.client.post(reverse('accounts:register'), {
            'username': 'charlie',
            'first_name': 'Charlie',
            'last_name': 'K',
            'email': 'charlie@example.com',
            'phone': '9876500001',
            'password1': 'SafePass#99',
            'password2': 'SafePass#99',
        })
        self.assertEqual(reg.status_code, 302)
        charlie = User.objects.get(username='charlie')
        self.assertTrue(hasattr(charlie, 'profile'))
        self.assertEqual(Cart.objects.get(user=charlie).total_items, 2)

    # ---- Cart, Add-ons, Coupon Validation & Server-Side Checkout ----
    def test_cart_coupon_and_server_side_checkout(self):
        self.client.force_login(self.user_a)
        # Add Chicken Burger (discount_price 109) + Extra Cheese (20) = 129 unit * 1 = 129
        self.client.post(
            reverse('cart:add'),
            {'product_id': self.chicken_burger.id, 'quantity': 1, 'add_ons': [self.addon_cheese.id]},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        cart = Cart.objects.get(user=self.user_a)
        self.assertEqual(cart.subtotal, Decimal('129.00'))

        # Expired coupon rejected
        self.client.post(reverse('cart:apply_coupon'), {'code': 'OLD10'})
        cart.refresh_from_db()
        self.assertIsNone(cart.coupon)

        # Valid coupon applied (20% of 129 = 25.80)
        self.client.post(reverse('cart:apply_coupon'), {'code': 'SAVE20'})
        cart.refresh_from_db()
        self.assertEqual(cart.coupon, self.coupon_pct)
        self.assertEqual(cart.discount_amount, Decimal('25.80'))

        # Update quantity via AJAX (inc -> qty 2 -> subtotal 258, discount 51.60)
        item = cart.items.first()
        upd = self.client.post(
            reverse('cart:update', args=[item.id]),
            {'action': 'inc'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(upd.json()['subtotal'], '258.00')
        self.assertEqual(upd.json()['discount'], '51.60')

        # Checkout with delivery (delivery fee 30 since subtotal 258 < 299)
        resp = self.client.post(reverse('orders:checkout'), {
            'full_name': 'Alice Demo',
            'phone': '9876543210',
            'email': 'alice@example.com',
            'fulfillment_type': 'delivery',
            'address': '100 Feet Road, Indiranagar, Bengaluru 560038',
            'landmark': 'Near Metro',
            'payment_method': 'cod',
            # Malicious client attempt to tamper price should be ignored
            'total_amount': '1.00',
        })
        self.assertEqual(resp.status_code, 302)
        order = Order.objects.get(user=self.user_a)
        self.assertEqual(order.subtotal, Decimal('258.00'))
        self.assertEqual(order.discount_amount, Decimal('51.60'))
        self.assertEqual(order.delivery_fee, Decimal('30.00'))
        self.assertEqual(order.total_amount, Decimal('236.40'))
        # Cart cleared
        self.assertEqual(cart.items.count(), 0)

        # Price snapshot remains intact even if product price changes later
        self.chicken_burger.discount_price = Decimal('120.00')
        self.chicken_burger.save()
        self.assertEqual(order.items.first().unit_price, Decimal('129.00'))

    # ---- Order Tracking & Security Ownership Check ----
    def test_order_ownership_security(self):
        order_a = Order.objects.create(
            user=self.user_a,
            full_name='Alice',
            phone='9876543210',
            email='alice@example.com',
            address='Indiranagar, Bengaluru',
            total_amount=Decimal('100.00'),
        )
        # User A can view & query status API
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.get(reverse('orders:track_detail', args=[order_a.order_number])).status_code, 200)
        self.assertEqual(self.client.get(reverse('orders:status_api', args=[order_a.order_number])).status_code, 200)

        # User B MUST be blocked from User A's order
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(reverse('orders:track_detail', args=[order_a.order_number])).status_code, 403)
        self.assertEqual(self.client.get(reverse('orders:status_api', args=[order_a.order_number])).status_code, 403)
        self.assertEqual(self.client.get(reverse('orders:confirmation', args=[order_a.order_number])).status_code, 404)

    # ---- Wishlist & Review ----
    def test_wishlist_and_review(self):
        # Anonymous blocked
        self.assertEqual(self.client.post(reverse('menu:toggle_wishlist', args=[self.masala_tea.id])).status_code, 401)
        self.client.force_login(self.user_a)
        r1 = self.client.post(reverse('menu:toggle_wishlist', args=[self.masala_tea.id]))
        self.assertTrue(r1.json()['in_wishlist'])
        self.assertEqual(WishlistItem.objects.count(), 1)
        r2 = self.client.post(reverse('menu:toggle_wishlist', args=[self.masala_tea.id]))
        self.assertFalse(r2.json()['in_wishlist'])

        self.client.post(reverse('menu:product_detail', args=[self.masala_tea.slug]), {'rating': 5, 'comment': 'So comforting!'})
        self.assertEqual(Review.objects.filter(product=self.masala_tea, user=self.user_a).count(), 1)

    # ---- Admin Dashboard Permissions & Actions ----
    def test_dashboard_permissions_and_crud(self):
        # Anonymous redirected
        self.assertEqual(self.client.get(reverse('dashboard:overview')).status_code, 302)
        # Normal customer redirected
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.get(reverse('dashboard:overview')).status_code, 302)
        # Staff allowed
        self.client.force_login(self.staff)
        for name in ('overview', 'products', 'categories', 'orders', 'customers', 'coupons', 'messages'):
            self.assertEqual(self.client.get(reverse(f'dashboard:{name}')).status_code, 200)

        order = Order.objects.create(
            user=self.user_a,
            full_name='Alice',
            phone='9876543210',
            email='alice@example.com',
            address='Indiranagar',
            total_amount=Decimal('75.00'),
        )
        self.client.post(reverse('dashboard:order_detail', args=[order.order_number]), {
            'status': Order.Status.COMPLETED,
            'payment_status': Order.PaymentStatus.PAID,
        })
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.COMPLETED)
        self.assertIsNotNone(order.completed_at)
