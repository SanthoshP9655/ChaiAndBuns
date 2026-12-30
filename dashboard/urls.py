from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('products/', views.product_list, name='products'),
    path('products/add/', views.product_create, name='product_add'),
    path('products/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('products/<int:pk>/toggle/<str:field>/', views.product_toggle, name='product_toggle'),
    path('categories/', views.category_list, name='categories'),
    path('categories/<int:pk>/delete/', views.category_delete, name='category_delete'),
    path('orders/', views.order_list, name='orders'),
    path('orders/<str:order_number>/', views.order_detail, name='order_detail'),
    path('customers/', views.customer_list, name='customers'),
    path('coupons/', views.coupon_list, name='coupons'),
    path('coupons/<int:pk>/toggle/', views.coupon_toggle, name='coupon_toggle'),
    path('coupons/<int:pk>/delete/', views.coupon_delete, name='coupon_delete'),
    path('messages/', views.message_list, name='messages'),
    path('messages/<int:pk>/toggle/', views.message_toggle, name='message_toggle'),
]

