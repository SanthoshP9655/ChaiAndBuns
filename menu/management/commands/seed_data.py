"""
Django management command to seed CHAI & BUNS with realistic demo data.

Usage:
    python manage.py seed_data
"""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Address
from core.models import ContactMessage
from menu.models import Category, Product, ProductAddOn, Review
from orders.models import Coupon, Order, OrderItem

User = get_user_model()


def existing_image(relative_path: str) -> str:
    """Attach an image path only if the file actually exists inside MEDIA_ROOT."""
    if relative_path and (Path(settings.MEDIA_ROOT) / relative_path).exists():
        return relative_path
    return ''


class Command(BaseCommand):
    help = 'Seed the database with CHAI & BUNS categories, products, add-ons, coupons, reviews, and sample orders.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Seeding CHAI & BUNS database...'))

        # ------------------------------------------------------------------
        # 1. Categories
        # ------------------------------------------------------------------
        categories_data = [
            ('Tea', 'Steaming Indian chai brewed fresh with whole spices and real milk.', 1, 'products/masala-tea.png'),
            ('Coffee', 'Bold South Indian filter coffee and rich frothy iced brews.', 2, 'products/filter-coffee.png'),
            ('Snacks', 'Crispy hot bites baked and fried fresh every hour.', 3, 'products/samosa.png'),
            ('Burgers', 'Juicy patties stacked inside warm toasted brioche buns.', 4, 'products/classic-veg-burger.png'),
            ('Combos', 'Value meals pairing our bestselling sips and crispy bites.', 5, 'products/combo-burger.png'),
        ]
        categories = {}
        for name, desc, order, img in categories_data:
            cat, _ = Category.objects.update_or_create(
                name=name,
                defaults={
                    'description': desc,
                    'display_order': order,
                    'is_active': True,
                    'image': existing_image(img),
                },
            )
            categories[name] = cat

        # ------------------------------------------------------------------
        # 2. Product Add-ons
        # ------------------------------------------------------------------
        addons_data = [
            ('Extra Cheese', '20.00', True),
            ('Ginger Shot', '10.00', True),
            ('Extra Cardamom', '10.00', True),
            ('Whipped Cream', '25.00', True),
            ('Caramel Drizzle', '20.00', True),
            ('Peri-Peri Masala', '15.00', True),
            ('Mint Chutney', '10.00', True),
            ('Garlic Mayo Dip', '15.00', True),
            ('Jalapeños', '15.00', True),
            ('Extra Chicken Patty', '55.00', False),
        ]
        addons = {}
        for name, price, is_veg in addons_data:
            addon, _ = ProductAddOn.objects.update_or_create(
                name=name,
                defaults={
                    'price': Decimal(price),
                    'is_veg': is_veg,
                    'is_available': True,
                },
            )
            addons[name] = addon

        tea_addons = ['Ginger Shot', 'Extra Cardamom']
        coffee_addons = ['Whipped Cream', 'Caramel Drizzle']
        snack_addons = ['Mint Chutney', 'Garlic Mayo Dip', 'Peri-Peri Masala', 'Extra Cheese']
        veg_burger_addons = ['Extra Cheese', 'Jalapeños', 'Garlic Mayo Dip', 'Peri-Peri Masala']
        chicken_burger_addons = ['Extra Cheese', 'Jalapeños', 'Garlic Mayo Dip', 'Extra Chicken Patty']

        # ------------------------------------------------------------------
        # 3. Products (All items requested in Master Prompt)
        # ------------------------------------------------------------------
        products_data = [
            # TEA
            ('Tea', 'Regular Tea', 'Classic kadak milk tea brewed to perfection.', 'Freshly boiled Assam tea leaves simmered with rich farm milk and balanced sweetness.', '15.00', None, 'veg', True, '10.00', '20.00', True, True, False, 5, 'products/masala-tea.png', tea_addons),
            ('Tea', 'Ginger Tea', 'Zesty crushed ginger infused in hot kadak chai.', 'Hand-pounded fresh ginger root steeped with aromatic Assam tea and creamy milk.', '20.00', None, 'veg', True, '10.00', '20.00', True, False, False, 5, 'products/masala-tea.png', tea_addons),
            ('Tea', 'Masala Tea', 'Signature spiced kulhad chai with cardamom & cinnamon.', 'Our house-special blend of crushed cardamom, ginger, cinnamon, cloves, and black pepper.', '25.00', None, 'veg', True, '10.00', '25.00', True, True, False, 6, 'products/masala-tea.png', tea_addons),
            ('Tea', 'Cardamom Tea', 'Fragrant elaichi chai with smooth creamy finish.', 'Slow-brewed tea infused with freshly crushed green cardamom pods for a soothing aroma.', '25.00', None, 'veg', True, '10.00', '20.00', False, False, False, 6, 'products/masala-tea.png', tea_addons),
            ('Tea', 'Lemon Tea', 'Refreshing citrus black tea with honey notes.', 'Light amber tea brightened with fresh lemon juice, mint leaf, and a subtle touch of honey.', '20.00', None, 'veg', True, '10.00', '20.00', False, False, False, 4, 'products/lemon-tea.png', ['Ginger Shot']),
            ('Tea', 'Green Tea', 'Light antioxidant-rich whole-leaf green tea.', 'Delicate steamed green tea leaves brewed gently for a crisp, clean, revitalizing cup.', '25.00', None, 'veg', True, '10.00', '20.00', False, False, False, 4, 'products/lemon-tea.png', ['Ginger Shot']),

            # COFFEE
            ('Coffee', 'Filter Coffee', 'Authentic frothy South Indian brass davara coffee.', 'Freshly dripped chicory-blended decoction frothed high with steaming full-cream milk.', '30.00', None, 'veg', True, '15.00', '30.00', True, True, False, 5, 'products/filter-coffee.png', coffee_addons),
            ('Coffee', 'Black Coffee', 'Bold, clean roasted Arabica cup with zero milk.', 'Rich aromatic dark-roast coffee served piping hot for pure coffee lovers.', '25.00', None, 'veg', True, '10.00', '20.00', False, False, False, 4, 'products/filter-coffee.png', []),
            ('Coffee', 'Milk Coffee', 'Smooth, comforting hot café milk coffee.', 'Silky steamed milk blended with our fresh roasted espresso-style decoction.', '30.00', None, 'veg', True, '10.00', '25.00', False, False, False, 5, 'products/filter-coffee.png', coffee_addons),
            ('Coffee', 'Cold Coffee', 'Thick chilled coffee shake topped with cocoa foam.', 'Blended iced coffee with creamy milk, rich chocolate swirl, and velvety froth on top.', '79.00', '69.00', 'veg', True, '20.00', '40.00', True, True, False, 5, 'products/cold-coffee.png', coffee_addons),

            # SNACKS
            ('Snacks', 'Samosa', 'Golden flaky Punjabi samosa with dual chutneys.', 'Crisp pastry pocket stuffed with spiced potato, green peas, and roasted coriander seeds.', '15.00', None, 'veg', False, '0.00', '0.00', True, True, False, 4, 'products/samosa.png', ['Mint Chutney', 'Garlic Mayo Dip']),
            ('Snacks', 'Veg Puff', 'Hot oven-baked puff pastry with savory veg masala.', 'Buttery layered puff filled with spiced carrots, peas, beans, and caramelized onions.', '20.00', None, 'veg', False, '0.00', '0.00', True, False, False, 4, 'products/veg-puff.png', ['Mint Chutney', 'Garlic Mayo Dip']),
            ('Snacks', 'Egg Puff', 'Crispy bakery puff filled with spiced boiled egg.', 'Flaky golden pastry wrapping half a boiled egg tossed in peppery onion-tomato masala.', '30.00', None, 'egg', False, '0.00', '0.00', False, False, False, 4, 'products/egg-puff.png', ['Mint Chutney', 'Garlic Mayo Dip']),
            ('Snacks', 'French Fries', 'Golden crispy salted potato fries with dips.', 'Double-fried crunchy potato batons served piping hot with tomato ketchup.', '70.00', None, 'veg', True, '25.00', '45.00', True, True, False, 7, 'products/french-fries.png', snack_addons),
            ('Snacks', 'Sandwich', 'Toasted triple-layer grilled club veg sandwich.', 'Crispy butter-toasted bread stacked with cucumber, tomato, spiced potato, mint chutney, and cheese.', '69.00', '59.00', 'veg', False, '0.00', '0.00', False, True, False, 8, 'products/sandwich.png', snack_addons),
            ('Snacks', 'Nuggets', '6 pcs crunchy golden chicken nuggets with dip.', 'Tender chicken bites coated in crisp golden crumbs served alongside smoky garlic dip.', '99.00', None, 'non_veg', True, '35.00', '65.00', False, False, False, 8, 'products/nuggets.png', ['Garlic Mayo Dip', 'Peri-Peri Masala', 'Extra Cheese']),

            # BURGERS
            ('Burgers', 'Classic Veg Burger', 'Crispy herb aloo tikki with fresh lettuce & mayo.', 'Signature spiced veg patty layered with crunchy lettuce, tomato, onion, and creamy house sauce on a toasted sesame bun.', '79.00', None, 'veg', False, '0.00', '0.00', True, True, False, 10, 'products/classic-veg-burger.png', veg_burger_addons),
            ('Burgers', 'Cheese Burger', 'Melted golden cheddar over our crispy signature patty.', 'Warm toasted brioche bun stacked with crispy veg patty, molten cheddar slice, pickles, and tangy burger sauce.', '99.00', None, 'veg', False, '0.00', '0.00', True, True, False, 10, 'products/cheese-burger.png', veg_burger_addons),
            ('Burgers', 'Double Cheese Burger', 'Double patty & double molten cheddar indulgence.', 'Two crispy patties generously draped with double melted cheddar, caramelized onions, and smoky mayo.', '139.00', '125.00', 'veg', False, '0.00', '0.00', False, True, False, 12, 'products/cheese-burger.png', veg_burger_addons),
            ('Burgers', 'Chicken Burger', 'Juicy grilled chicken patty with crisp lettuce.', 'Seasoned tender chicken fillet topped with fresh lettuce, crunchy onions, and creamy mayo in a warm bun.', '129.00', None, 'non_veg', False, '0.00', '0.00', True, True, False, 12, 'products/chicken-burger.png', chicken_burger_addons),
            ('Burgers', 'Spicy Chicken Burger', 'Fiery peri-peri chicken fillet with chipotle mayo.', 'Crispy chicken dusted in house spice rub with jalapeños, slaw, and smoky spicy chipotle sauce.', '149.00', None, 'non_veg', False, '0.00', '0.00', False, False, False, 12, 'products/chicken-burger.png', chicken_burger_addons),
            ('Burgers', 'Crispy Chicken Burger', 'Extra-crunchy buttermilk fried chicken supreme.', 'Thick crunch-coated chicken thigh fillet with melted cheddar, shredded iceberg lettuce, and garlic aioli.', '159.00', '145.00', 'non_veg', False, '0.00', '0.00', True, True, False, 14, 'products/chicken-burger.png', chicken_burger_addons),

            # COMBOS
            ('Combos', 'Tea + Samosa', 'Hot Masala Tea paired with 2 golden samosas.', 'The ultimate Indian evening snack duo — steaming kulhad Masala Tea with two crisp Punjabi samosas.', '50.00', '45.00', 'veg', False, '0.00', '0.00', True, True, True, 6, 'products/samosa.png', tea_addons + ['Mint Chutney']),
            ('Combos', 'Coffee + Sandwich', 'Filter Coffee & Grilled Veg Club Sandwich.', 'Beat the workday slump with our freshly frothed Filter Coffee and toasted triple-layer veg sandwich.', '95.00', '85.00', 'veg', False, '0.00', '0.00', False, True, True, 8, 'products/sandwich.png', coffee_addons + ['Extra Cheese']),
            ('Combos', 'Burger + Fries', 'Classic Veg Burger with Regular Crispy Fries.', 'Crunchy golden fries served alongside our juicy Classic Veg Burger for a satisfying quick bite.', '139.00', '129.00', 'veg', False, '0.00', '0.00', True, True, True, 12, 'products/combo-burger.png', veg_burger_addons + ['Peri-Peri Masala']),
            ('Combos', 'Burger Combo', 'Burger + Fries + Chilled Drink value feast.', 'Complete café meal featuring our signature Burger, crispy golden French Fries, and a refreshing chilled drink.', '179.00', '159.00', 'veg', False, '0.00', '0.00', True, True, True, 14, 'products/combo-burger.png', veg_burger_addons + ['Peri-Peri Masala']),
        ]

        products = {}
        for row in products_data:
            (
                cat_name, name, short_desc, desc, price, disc_price, food_type,
                has_sizes, med_extra, lrg_extra, bestseller, featured, combo,
                prep, img_rel, addon_names
            ) = row
            product, _ = Product.objects.update_or_create(
                name=name,
                defaults={
                    'category': categories[cat_name],
                    'short_description': short_desc,
                    'description': desc,
                    'price': Decimal(price),
                    'discount_price': Decimal(disc_price) if disc_price else None,
                    'food_type': food_type,
                    'has_sizes': has_sizes,
                    'medium_extra_price': Decimal(med_extra),
                    'large_extra_price': Decimal(lrg_extra),
                    'is_bestseller': bestseller,
                    'is_featured': featured,
                    'is_combo': combo,
                    'is_available': True,
                    'prep_time_minutes': prep,
                    'image': existing_image(img_rel),
                },
            )
            product.add_ons.set([addons[a] for a in addon_names if a in addons])
            products[name] = product

        # ------------------------------------------------------------------
        # 4. Coupons
        # ------------------------------------------------------------------
        now = timezone.now()
        coupons_data = [
            ('WELCOME20', '20% off on your first order (up to ₹100).', Coupon.DiscountType.PERCENTAGE, '20.00', '99.00', '100.00', 365),
            ('CHAI50', 'Flat ₹50 off on orders above ₹249.', Coupon.DiscountType.FIXED, '50.00', '249.00', None, 180),
            ('BURGER15', '15% off on burger cravings above ₹149.', Coupon.DiscountType.PERCENTAGE, '15.00', '149.00', '80.00', 180),
            ('FREESHIP', 'Flat ₹30 off to cover your delivery fee.', Coupon.DiscountType.FIXED, '30.00', '129.00', None, 120),
        ]
        for code, desc, dtype, val, min_amt, max_disc, days in coupons_data:
            Coupon.objects.update_or_create(
                code=code,
                defaults={
                    'description': desc,
                    'discount_type': dtype,
                    'discount_value': Decimal(val),
                    'min_order_amount': Decimal(min_amt),
                    'max_discount_amount': Decimal(max_disc) if max_disc else None,
                    'valid_from': now - timedelta(days=1),
                    'valid_until': now + timedelta(days=days),
                    'is_active': True,
                },
            )

        # ------------------------------------------------------------------
        # 5. Demo Customers, Reviews & Sample Orders (only if absent)
        # ------------------------------------------------------------------
        demo_users = [
            ('ananya', 'Ananya', 'Sharma', 'ananya@example.com', '9876501234'),
            ('rohan', 'Rohan', 'Verma', 'rohan@example.com', '9876505678'),
            ('priya', 'Priya', 'Nair', 'priya@example.com', '9876509012'),
        ]
        created_users = {}
        for username, first, last, email, phone in demo_users:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'first_name': first, 'last_name': last, 'email': email},
            )
            if created:
                user.set_password('ChaiDemo@2026')
                user.save()
                if hasattr(user, 'profile'):
                    user.profile.phone = phone
                    user.profile.save()
                Address.objects.create(
                    user=user,
                    label=Address.Label.HOME,
                    full_name=f'{first} {last}',
                    phone=phone,
                    street_address='42 Indiranagar 100 Feet Road, Flat 3B',
                    landmark='Near Metro Station',
                    city='Bengaluru',
                    pincode='560038',
                    is_default=True,
                )
            created_users[username] = user

        # Sample Reviews
        reviews_data = [
            ('Masala Tea', 'ananya', 5, 'Tastes just like homemade kulhad chai! Perfect cardamom kick and arrives piping hot every evening.'),
            ('Classic Veg Burger', 'rohan', 5, 'Super crispy patty and soft toasted bun. Best budget-friendly burger near our college!'),
            ('Filter Coffee', 'priya', 5, 'Authentic frothy South Indian decoction. My go-to morning pick-me-up before work.'),
            ('Crispy Chicken Burger', 'rohan', 4, 'Really crunchy chicken fillet and creamy garlic sauce. Totally worth ₹145.'),
            ('Burger Combo', 'ananya', 5, 'Unbeatable value for ₹159. Fries stay crisp and the iced drink pairs amazingly.'),
            ('Samosa', 'priya', 5, 'Flaky outer crust and spicy potato filling. Green mint chutney steals the show!'),
        ]
        for prod_name, uname, rating, comment in reviews_data:
            Review.objects.get_or_create(
                product=products[prod_name],
                user=created_users[uname],
                defaults={'rating': rating, 'comment': comment, 'is_approved': True},
            )

        # Sample Historical Orders (for Chart.js analytics on Dashboard)
        if Order.objects.count() == 0:
            sample_orders = [
                ('ananya', 5, Order.Status.COMPLETED, Order.FulfillmentType.DELIVERY, [('Masala Tea', 2), ('Samosa', 3), ('Classic Veg Burger', 1)]),
                ('rohan', 4, Order.Status.COMPLETED, Order.FulfillmentType.PICKUP, [('Burger Combo', 1), ('Cold Coffee', 1)]),
                ('priya', 3, Order.Status.COMPLETED, Order.FulfillmentType.DELIVERY, [('Filter Coffee', 2), ('Sandwich', 1), ('Veg Puff', 2)]),
                ('ananya', 2, Order.Status.COMPLETED, Order.FulfillmentType.DELIVERY, [('Crispy Chicken Burger', 1), ('French Fries', 1), ('Ginger Tea', 2)]),
                ('rohan', 1, Order.Status.COMPLETED, Order.FulfillmentType.DELIVERY, [('Cheese Burger', 2), ('Cold Coffee', 2)]),
                ('priya', 0, Order.Status.PREPARING, Order.FulfillmentType.DELIVERY, [('Masala Tea', 2), ('Burger Combo', 1)]),
                ('ananya', 0, Order.Status.PLACED, Order.FulfillmentType.PICKUP, [('Filter Coffee', 1), ('Egg Puff', 2)]),
            ]
            for uname, days_ago, status, fulfillment, line_specs in sample_orders:
                user = created_users[uname]
                subtotal = Decimal('0.00')
                order = Order.objects.create(
                    user=user,
                    full_name=user.get_full_name(),
                    phone=user.profile.phone or '9876501234',
                    email=user.email,
                    fulfillment_type=fulfillment,
                    address='42 Indiranagar 100 Feet Road, Bengaluru - 560038' if fulfillment == Order.FulfillmentType.DELIVERY else '',
                    payment_method=Order.PaymentMethod.COD if fulfillment == Order.FulfillmentType.DELIVERY else Order.PaymentMethod.PAY_AT_SHOP,
                    payment_status=Order.PaymentStatus.PAID if status == Order.Status.COMPLETED else Order.PaymentStatus.PENDING,
                    status=status,
                )
                for pname, qty in line_specs:
                    prod = products[pname]
                    item = OrderItem.objects.create(
                        order=order,
                        product=prod,
                        product_name=prod.name,
                        unit_price=prod.effective_price,
                        quantity=qty,
                        line_total=prod.effective_price * qty,
                    )
                    subtotal += item.line_total
                delivery = Decimal('0.00') if (fulfillment == Order.FulfillmentType.PICKUP or subtotal >= settings.FREE_DELIVERY_THRESHOLD) else settings.DELIVERY_FEE
                order.subtotal = subtotal
                order.delivery_fee = delivery
                order.total_amount = subtotal + delivery
                created_time = now - timedelta(days=days_ago, hours=2)
                order.save()
                Order.objects.filter(pk=order.pk).update(created_at=created_time, updated_at=created_time)

        if ContactMessage.objects.count() == 0:
            ContactMessage.objects.create(
                name='Karthik Rao',
                email='karthik@example.com',
                phone='9845012345',
                subject='Office Evening Tea Catering',
                message='Hi! We are a team of 25 near Indiranagar looking for daily evening masala chai and samosa combos.',
                is_resolved=False,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed complete! Categories: {Category.objects.count()}, '
                f'Add-ons: {ProductAddOn.objects.count()}, '
                f'Products: {Product.objects.count()}, '
                f'Coupons: {Coupon.objects.count()}, '
                f'Reviews: {Review.objects.count()}, '
                f'Orders: {Order.objects.count()}.'
            )
        )

