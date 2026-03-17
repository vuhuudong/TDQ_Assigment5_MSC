from django.contrib import admin
from django.urls import path
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index),
    path('login/', views.login_view),
    path('register/', views.register_view),
    path('logout/', views.logout_view),
    path('books/', views.book_list),
    path('books/add/', views.add_book),
    path('books/<int:book_id>/edit/', views.edit_book),
    path('books/<int:book_id>/delete/', views.delete_book),
    path('books/<int:book_id>/add-to-cart/', views.add_to_cart_from_books),
    path('customers/', views.customer_list),
    path('customers/add/', views.add_customer),
    path('cart/<int:customer_id>/', views.view_cart),
    path('cart/<int:customer_id>/add/', views.add_cart_item),
    path('cart/<int:customer_id>/remove/<int:item_id>/', views.remove_cart_item),
    path('cart/<int:customer_id>/checkout/', views.checkout),
]
