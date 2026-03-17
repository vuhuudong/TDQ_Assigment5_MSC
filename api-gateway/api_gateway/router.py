class ServiceRouter:
    """
    Route Book → books_db, Customer → customers_db, Cart/CartItem → carts_db.
    All other models (auth, sessions, etc.) stay on default.
    Never migrate the unmanaged service models.
    """
    _BOOK_MODELS     = frozenset(['book'])
    _CUSTOMER_MODELS = frozenset(['customer'])
    _CART_MODELS     = frozenset(['cart', 'cartitem'])
    _EXTERNAL_MODELS = _BOOK_MODELS | _CUSTOMER_MODELS | _CART_MODELS

    def _db_for_model(self, model):
        name = model.__name__.lower()
        if name in self._BOOK_MODELS:     return 'books_db'
        if name in self._CUSTOMER_MODELS: return 'customers_db'
        if name in self._CART_MODELS:     return 'carts_db'
        return None

    def db_for_read(self, model, **hints):
        return self._db_for_model(model)

    def db_for_write(self, model, **hints):
        return self._db_for_model(model)

    def allow_relation(self, obj1, obj2, **hints):
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label == 'services':
            if model_name in self._EXTERNAL_MODELS:
                return False
            return db == 'default'
        return db == 'default'
