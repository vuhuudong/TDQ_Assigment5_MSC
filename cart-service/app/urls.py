from django.urls import path
from .views import CartCreate, CartByCustomer, AddCartItem, ViewCart, DeleteCartItem, ClearCart

urlpatterns = [
    path('carts/', CartCreate.as_view()),
    path('carts/by-customer/<int:customer_id>/', CartByCustomer.as_view()),
    path('carts/<int:customer_id>/', ViewCart.as_view()),
    path('carts/<int:customer_id>/clear/', ClearCart.as_view()),
    path('cart-items/', AddCartItem.as_view()),
    path('cart-items/<int:item_id>/', DeleteCartItem.as_view()),
]
