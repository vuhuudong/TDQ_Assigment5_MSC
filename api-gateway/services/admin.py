from django.contrib import admin
from .models import Book, Customer, Cart, CartItem, UserProfile


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'author', 'price', 'stock')
    search_fields = ('title', 'author')
    list_filter = ('author',)
    ordering = ('title',)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'email')
    search_fields = ('name', 'email')
    ordering = ('name',)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer_id')
    ordering = ('customer_id',)


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'cart_id', 'book_id', 'quantity')
    list_filter = ('book_id',)
    ordering = ('cart_id',)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'customer_id')
    list_filter = ('role',)
    search_fields = ('user__username',)
