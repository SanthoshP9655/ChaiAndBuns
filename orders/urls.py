from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('checkout/', views.checkout, name='checkout'),
    path('confirmation/<str:order_number>/', views.order_confirmation, name='confirmation'),
    path('track/', views.track_order, name='track_lookup'),
    path('track/<str:order_number>/', views.track_order, name='track_detail'),
    path('api/status/<str:order_number>/', views.order_status_api, name='status_api'),
]

