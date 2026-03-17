from django.db import models
from django.contrib.auth.models import User


class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField(default=0)

    class Meta:
        managed = False
        db_table = 'app_book'
        app_label = 'services'

    def __str__(self):
        return f"{self.title} — {self.author}"


class Customer(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)

    class Meta:
        managed = False
        db_table = 'app_customer'
        app_label = 'services'

    def __str__(self):
        return f"{self.name} ({self.email})"


class Cart(models.Model):
    customer_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'app_cart'
        app_label = 'services'

    def __str__(self):
        return f"Giỏ hàng #{self.id} (Khách #{self.customer_id})"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.DO_NOTHING, db_constraint=False)
    book_id = models.IntegerField()
    quantity = models.IntegerField(default=1)

    class Meta:
        managed = False
        db_table = 'app_cartitem'
        app_label = 'services'

    def __str__(self):
        return f"Sách #{self.book_id} x{self.quantity}"


class UserProfile(models.Model):
    ROLE_ADMIN = "admin"
    ROLE_CUSTOMER = "customer"
    ROLE_CHOICES = (
        (ROLE_ADMIN, "Admin"),
        (ROLE_CUSTOMER, "Customer"),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_CUSTOMER)
    customer_id = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = "services_userprofile"

    def __str__(self):
        return f"{self.user.username} ({self.role})"
