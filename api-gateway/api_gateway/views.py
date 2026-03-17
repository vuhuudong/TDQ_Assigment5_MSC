from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render, redirect
import requests

from services.models import UserProfile

BOOK_SERVICE_URL = "http://book-service:8000"
CART_SERVICE_URL = "http://cart-service:8000"
CUSTOMER_SERVICE_URL = "http://customer-service:8000"


def _is_admin(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    profile = UserProfile.objects.filter(user=user).first()
    return bool(profile and profile.role == UserProfile.ROLE_ADMIN)


def _get_customer_id(user):
    profile = UserProfile.objects.filter(user=user).first()
    return profile.customer_id if profile else None


def _user_context(request):
    if not request.user.is_authenticated:
        return {"is_admin": False, "current_customer_id": None}
    return {
        "is_admin": _is_admin(request.user),
        "current_customer_id": _get_customer_id(request.user),
    }


def admin_required(view_func):
    @wraps(view_func)
    @login_required(login_url="/login/")
    def _wrapped(request, *args, **kwargs):
        if not _is_admin(request.user):
            messages.error(request, "You do not have permission to access this page.")
            return redirect("/")
        return view_func(request, *args, **kwargs)
    return _wrapped


# ──────────────────────────────────────────────
# Auth views
# ──────────────────────────────────────────────

def index(request):
    ctx = _user_context(request)
    if ctx["is_admin"]:
        # summary counts for admin dashboard
        try:
            books_count = len(requests.get(f"{BOOK_SERVICE_URL}/books/", timeout=5).json())
        except Exception:
            books_count = 0
        try:
            customers_count = len(requests.get(f"{CUSTOMER_SERVICE_URL}/customers/", timeout=5).json())
        except Exception:
            customers_count = 0
        ctx.update({"books_count": books_count, "customers_count": customers_count})
    return render(request, "index.html", ctx)


def login_view(request):
    if request.user.is_authenticated:
        return redirect("/")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect(request.POST.get("next") or "/")
        messages.error(request, "Invalid username or password.")
    return render(request, "login.html", {"next": request.GET.get("next", "")})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("/")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password_confirm = request.POST.get("password_confirm", "")
        if not username or not name or not email or not password:
            messages.error(request, "All fields are required.")
            return render(request, "register.html")
        if password != password_confirm:
            messages.error(request, "Password confirmation does not match.")
            return render(request, "register.html")
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, "register.html")
        try:
            customer_res = requests.post(
                f"{CUSTOMER_SERVICE_URL}/customers/",
                json={"name": name, "email": email},
                timeout=5,
            )
        except requests.exceptions.RequestException:
            messages.error(request, "Customer service is unavailable. Please try again.")
            return render(request, "register.html")
        if customer_res.status_code != 201:
            messages.error(request, "Cannot create customer profile. Please check your data.")
            return render(request, "register.html")
        customer_id = customer_res.json().get("id")
        user = User.objects.create_user(username=username, email=email, password=password)
        UserProfile.objects.create(user=user, role=UserProfile.ROLE_CUSTOMER, customer_id=customer_id)
        login(request, user)
        return redirect("/")
    return render(request, "register.html")


@login_required(login_url="/login/")
def logout_view(request):
    logout(request)
    return redirect("/login/")


# ──────────────────────────────────────────────
# Book views
# ──────────────────────────────────────────────

@login_required(login_url="/login/")
def book_list(request):
    search = request.GET.get("search", "").strip()
    try:
        r = requests.get(f"{BOOK_SERVICE_URL}/books/", timeout=5)
        books = r.json() if r.status_code == 200 else []
    except requests.exceptions.RequestException:
        books = []
    if search:
        sl = search.lower()
        books = [b for b in books if sl in b.get("title", "").lower() or sl in b.get("author", "").lower()]
    ctx = _user_context(request)
    ctx.update({"books": books, "search": search})
    return render(request, "books.html", ctx)


@admin_required
def add_book(request):
    if request.method == "POST":
        data = {
            "title": request.POST.get("title"),
            "author": request.POST.get("author"),
            "price": request.POST.get("price"),
            "stock": request.POST.get("stock"),
        }
        try:
            requests.post(f"{BOOK_SERVICE_URL}/books/", json=data, timeout=5)
            messages.success(request, "Book added successfully.")
        except requests.exceptions.RequestException:
            messages.error(request, "Book service unavailable.")
        return redirect("/books/")
    return render(request, "add_book.html", _user_context(request))


@admin_required
def edit_book(request, book_id):
    # Fetch current book data
    try:
        r = requests.get(f"{BOOK_SERVICE_URL}/books/{book_id}/", timeout=5)
        book = r.json() if r.status_code == 200 else None
    except requests.exceptions.RequestException:
        book = None
    if not book:
        messages.error(request, "Book not found.")
        return redirect("/books/")
    if request.method == "POST":
        data = {
            "title": request.POST.get("title"),
            "author": request.POST.get("author"),
            "price": request.POST.get("price"),
            "stock": request.POST.get("stock"),
        }
        try:
            requests.put(f"{BOOK_SERVICE_URL}/books/{book_id}/", json=data, timeout=5)
            messages.success(request, "Book updated successfully.")
        except requests.exceptions.RequestException:
            messages.error(request, "Book service unavailable.")
        return redirect("/books/")
    ctx = _user_context(request)
    ctx["book"] = book
    return render(request, "edit_book.html", ctx)


@admin_required
def delete_book(request, book_id):
    if request.method == "POST":
        try:
            requests.delete(f"{BOOK_SERVICE_URL}/books/{book_id}/", timeout=5)
            messages.success(request, "Book deleted.")
        except requests.exceptions.RequestException:
            messages.error(request, "Book service unavailable.")
    return redirect("/books/")


@login_required(login_url="/login/")
def add_to_cart_from_books(request, book_id):
    """Customer clicks 'Add to Cart' directly on book list page."""
    if _is_admin(request.user):
        messages.error(request, "Admins do not have a cart.")
        return redirect("/books/")
    customer_id = _get_customer_id(request.user)
    if not customer_id:
        messages.error(request, "Customer profile not found.")
        return redirect("/books/")
    try:
        cart_r = requests.get(f"{CART_SERVICE_URL}/carts/by-customer/{customer_id}/", timeout=5)
        cart_id = cart_r.json().get("id") if cart_r.status_code == 200 else None
    except requests.exceptions.RequestException:
        cart_id = None
    quantity = int(request.POST.get("quantity", 1)) if request.method == "POST" else 1
    data = {"cart": cart_id, "book_id": book_id, "quantity": quantity}
    try:
        requests.post(f"{CART_SERVICE_URL}/cart-items/", json=data, timeout=5)
        messages.success(request, "Book added to your cart.")
    except requests.exceptions.RequestException:
        messages.error(request, "Cart service unavailable.")
    return redirect("/books/")


# ──────────────────────────────────────────────
# Customer views
# ──────────────────────────────────────────────

@admin_required
def customer_list(request):
    try:
        r = requests.get(f"{CUSTOMER_SERVICE_URL}/customers/", timeout=5)
        customers = r.json() if r.status_code == 200 else []
    except requests.exceptions.RequestException:
        customers = []
    return render(request, "customers.html", {"customers": customers, **_user_context(request)})


@admin_required
def add_customer(request):
    if request.method == "POST":
        data = {
            "name": request.POST.get("name"),
            "email": request.POST.get("email"),
        }
        try:
            requests.post(f"{CUSTOMER_SERVICE_URL}/customers/", json=data, timeout=5)
            messages.success(request, "Customer added.")
        except requests.exceptions.RequestException:
            messages.error(request, "Customer service unavailable.")
        return redirect("/customers/")
    return render(request, "add_customer.html", _user_context(request))


# ──────────────────────────────────────────────
# Cart views
# ──────────────────────────────────────────────

@login_required(login_url="/login/")
def view_cart(request, customer_id):
    if not _is_admin(request.user):
        own_customer_id = _get_customer_id(request.user)
        if own_customer_id != customer_id:
            messages.error(request, "You can only view your own cart.")
            return redirect("/")
    try:
        r = requests.get(f"{CART_SERVICE_URL}/carts/{customer_id}/", timeout=5)
        items = r.json() if r.status_code == 200 else []
    except requests.exceptions.RequestException:
        items = []
    # Enrich items with book title/price
    try:
        rb = requests.get(f"{BOOK_SERVICE_URL}/books/", timeout=5)
        books_list = rb.json() if rb.status_code == 200 else []
        books_map = {b["id"]: b for b in books_list}
    except requests.exceptions.RequestException:
        books_map = {}
    for item in items:
        book = books_map.get(item.get("book_id"))
        item["book_title"] = book["title"] if book else f"Book #{item.get('book_id')}"
        item["book_price"] = book["price"] if book else "—"
    return render(
        request,
        "cart.html",
        {"items": items, "customer_id": customer_id, "books": list(books_map.values()), **_user_context(request)},
    )


@login_required(login_url="/login/")
def add_cart_item(request, customer_id):
    if not _is_admin(request.user):
        own_customer_id = _get_customer_id(request.user)
        if own_customer_id != customer_id:
            messages.error(request, "You can only modify your own cart.")
            return redirect("/")
    if request.method == "POST":
        try:
            cart_r = requests.get(f"{CART_SERVICE_URL}/carts/by-customer/{customer_id}/", timeout=5)
            cart_id = cart_r.json().get("id") if cart_r.status_code == 200 else None
        except requests.exceptions.RequestException:
            cart_id = None
        data = {
            "cart": cart_id,
            "book_id": int(request.POST.get("book_id")),
            "quantity": int(request.POST.get("quantity", 1)),
        }
        try:
            requests.post(f"{CART_SERVICE_URL}/cart-items/", json=data, timeout=5)
        except requests.exceptions.RequestException:
            pass
    return redirect(f"/cart/{customer_id}/")


@login_required(login_url="/login/")
def remove_cart_item(request, customer_id, item_id):
    if not _is_admin(request.user):
        own_customer_id = _get_customer_id(request.user)
        if own_customer_id != customer_id:
            messages.error(request, "You can only modify your own cart.")
            return redirect("/")
    if request.method == "POST":
        try:
            requests.delete(f"{CART_SERVICE_URL}/cart-items/{item_id}/", timeout=5)
        except requests.exceptions.RequestException:
            pass
    return redirect(f"/cart/{customer_id}/")


@login_required(login_url="/login/")
def checkout(request, customer_id):
    if not _is_admin(request.user):
        own_customer_id = _get_customer_id(request.user)
        if own_customer_id != customer_id:
            messages.error(request, "You can only checkout your own cart.")
            return redirect("/")
    if request.method == "POST":
        try:
            requests.delete(f"{CART_SERVICE_URL}/carts/{customer_id}/clear/", timeout=5)
            messages.success(request, "Order placed successfully! Your cart has been cleared.")
        except requests.exceptions.RequestException:
            messages.error(request, "Checkout failed. Please try again.")
    return redirect(f"/cart/{customer_id}/")


BOOK_SERVICE_URL = "http://book-service:8000"
CART_SERVICE_URL = "http://cart-service:8000"
CUSTOMER_SERVICE_URL = "http://customer-service:8000"


def _is_admin(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    profile = UserProfile.objects.filter(user=user).first()
    return bool(profile and profile.role == UserProfile.ROLE_ADMIN)


def _get_customer_id(user):
    profile = UserProfile.objects.filter(user=user).first()
    return profile.customer_id if profile else None


def _user_context(request):
    if not request.user.is_authenticated:
        return {"is_admin": False, "current_customer_id": None}
    return {
        "is_admin": _is_admin(request.user),
        "current_customer_id": _get_customer_id(request.user),
    }


def admin_required(view_func):
    @wraps(view_func)
    @login_required(login_url="/login/")
    def _wrapped(request, *args, **kwargs):
        if not _is_admin(request.user):
            messages.error(request, "You do not have permission to access this page.")
            return redirect("/")
        return view_func(request, *args, **kwargs)

    return _wrapped


def index(request):
    return render(request, "index.html", _user_context(request))


def login_view(request):
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect(request.POST.get("next") or "/")
        messages.error(request, "Invalid username or password.")

    return render(request, "login.html", {"next": request.GET.get("next", "")})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password_confirm = request.POST.get("password_confirm", "")

        if not username or not name or not email or not password:
            messages.error(request, "All fields are required.")
            return render(request, "register.html")
        if password != password_confirm:
            messages.error(request, "Password confirmation does not match.")
            return render(request, "register.html")
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, "register.html")

        try:
            customer_res = requests.post(
                f"{CUSTOMER_SERVICE_URL}/customers/",
                json={"name": name, "email": email},
                timeout=5,
            )
        except requests.exceptions.RequestException:
            messages.error(request, "Customer service is unavailable. Please try again.")
            return render(request, "register.html")

        if customer_res.status_code != 201:
            messages.error(request, "Cannot create customer profile. Please check your data.")
            return render(request, "register.html")

        customer_id = customer_res.json().get("id")
        user = User.objects.create_user(username=username, email=email, password=password)
        UserProfile.objects.create(user=user, role=UserProfile.ROLE_CUSTOMER, customer_id=customer_id)
        login(request, user)
        return redirect("/")

    return render(request, "register.html")


@login_required(login_url="/login/")
def logout_view(request):
    logout(request)
    return redirect("/login/")


@login_required(login_url="/login/")
def book_list(request):
    try:
        r = requests.get(f"{BOOK_SERVICE_URL}/books/", timeout=5)
        books = r.json() if r.status_code == 200 else []
    except requests.exceptions.RequestException:
        books = []
    return render(request, "books.html", {"books": books, **_user_context(request)})


@admin_required
def add_book(request):
    if request.method == "POST":
        data = {
            "title": request.POST.get("title"),
            "author": request.POST.get("author"),
            "price": request.POST.get("price"),
            "stock": request.POST.get("stock"),
        }
        try:
            requests.post(f"{BOOK_SERVICE_URL}/books/", json=data, timeout=5)
        except requests.exceptions.RequestException:
            pass
        return redirect("/books/")
    return render(request, "add_book.html", _user_context(request))


@admin_required
def customer_list(request):
    try:
        r = requests.get(f"{CUSTOMER_SERVICE_URL}/customers/", timeout=5)
        customers = r.json() if r.status_code == 200 else []
    except requests.exceptions.RequestException:
        customers = []
    return render(request, "customers.html", {"customers": customers, **_user_context(request)})


@admin_required
def add_customer(request):
    if request.method == "POST":
        data = {
            "name": request.POST.get("name"),
            "email": request.POST.get("email"),
        }
        try:
            requests.post(f"{CUSTOMER_SERVICE_URL}/customers/", json=data, timeout=5)
        except requests.exceptions.RequestException:
            pass
        return redirect("/customers/")
    return render(request, "add_customer.html", _user_context(request))


@login_required(login_url="/login/")
def view_cart(request, customer_id):
    if not _is_admin(request.user):
        own_customer_id = _get_customer_id(request.user)
        if own_customer_id != customer_id:
            messages.error(request, "You can only view your own cart.")
            return redirect("/")

    try:
        r = requests.get(f"{CART_SERVICE_URL}/carts/{customer_id}/", timeout=5)
        items = r.json() if r.status_code == 200 else []
    except requests.exceptions.RequestException:
        items = []
    # Fetch books for the add-to-cart form
    try:
        rb = requests.get(f"{BOOK_SERVICE_URL}/books/", timeout=5)
        books = rb.json() if rb.status_code == 200 else []
    except requests.exceptions.RequestException:
        books = []
    return render(
        request,
        "cart.html",
        {"items": items, "customer_id": customer_id, "books": books, **_user_context(request)},
    )


@login_required(login_url="/login/")
def add_cart_item(request, customer_id):
    if not _is_admin(request.user):
        own_customer_id = _get_customer_id(request.user)
        if own_customer_id != customer_id:
            messages.error(request, "You can only modify your own cart.")
            return redirect("/")

    if request.method == "POST":
        # Fetch cart id for this customer
        try:
            # Get cart id via dedicated endpoint
            cart_r = requests.get(f"{CART_SERVICE_URL}/carts/by-customer/{customer_id}/", timeout=5)
            cart_id = cart_r.json().get("id") if cart_r.status_code == 200 else None
        except requests.exceptions.RequestException:
            cart_id = None
        data = {
            "cart": cart_id,
            "book_id": int(request.POST.get("book_id")),
            "quantity": int(request.POST.get("quantity", 1)),
        }
        try:
            requests.post(f"{CART_SERVICE_URL}/cart-items/", json=data, timeout=5)
        except requests.exceptions.RequestException:
            pass
    return redirect(f"/cart/{customer_id}/")
