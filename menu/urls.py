from django.urls import path

from . import views

app_name = 'menu'

urlpatterns = [
    path('', views.menu_list, name='menu_list'),
    path('wishlist/toggle/<int:product_id>/', views.toggle_wishlist, name='toggle_wishlist'),
    path('quick-view/<slug:slug>/', views.product_quick_view, name='quick_view'),
    path('<slug:slug>/', views.product_detail, name='product_detail'),
]

