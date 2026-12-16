import os
import sqlite3
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify
)
from werkzeug.security import (
    generate_password_hash, check_password_hash
)

try:
    import midtransclient
except ImportError:
    midtransclient = None


app = Flask(__name__)
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY", "replace-with-a-random-secret-key"
)

DATABASE = "nizaarstore.db"


# =========================
# DATABASE
# =========================

def get_db():
    con = sqlite3.connect(DATABASE)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with get_db() as con:

        con.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0
        )
        """)

        con.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL,
            image TEXT,
            description TEXT
        )
        """)

        con.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total INTEGER NOT NULL,
            status TEXT DEFAULT 'Pending Payment',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        con.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price INTEGER NOT NULL
        )
        """)

        # Automatically create an administrator account
        admin_email = os.environ.get(
            "NIZAAR_ADMIN_EMAIL", "admin@nizaarstore.com"
        )

        admin_password = os.environ.get(
            "NIZAAR_ADMIN_PASSWORD", "AdminNizaar123!"
        )

        admin = con.execute(
            "SELECT id FROM users WHERE email = ?",
            (admin_email,)
        ).fetchone()

        if not admin:
            con.execute("""
                INSERT INTO users
                (name, email, password, is_admin)
                VALUES (?, ?, ?, 1)
            """, (
                "NIZAARSTORE Administrator",
                admin_email,
                generate_password_hash(admin_password)
            ))

        # Initial product data
        count = con.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        if count == 0:

            products = [
                ("Android Smartphone", "Electronics", 2499000, 15,
                 "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=700",
                 "A smartphone for everyday needs."),

                ("14-Inch Laptop", "Computers", 6299000, 8,
                 "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=700",
                 "A laptop for studying and working."),

                ("Wireless Headphones", "Electronics", 349000, 20,
                 "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=700",
                 "Headphones with high-quality sound."),

                ("Wireless Mouse", "Computers", 129000, 30,
                 "https://images.unsplash.com/photo-1527814050087-3793815479db?w=700",
                 "A practical wireless mouse."),

                ("Mechanical Keyboard", "Computers", 499000, 15,
                 "https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=700",
                 "A keyboard designed for productivity."),

                ("Men's T-Shirt", "Fashion", 99000, 40,
                 "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=700",
                 "A casual everyday t-shirt."),

                ("Casual Jacket", "Fashion", 289000, 18,
                 "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=700",
                 "A jacket with a modern design."),

                ("Sneakers", "Shoes", 459000, 16,
                 "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=700",
                 "Casual everyday shoes."),

                ("Backpack", "Accessories", 219000, 22,
                 "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=700",
                 "A backpack for school and travel."),

                ("Wristwatch", "Accessories", 379000, 10,
                 "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=700",
                 "A minimalist wristwatch."),

                ("Water Bottle", "Home & Living", 59000, 50,
                 "https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=700",
                 "A practical water bottle."),

                ("LED Desk Lamp", "Home & Living", 149000, 25,
                 "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?w=700",
                 "A desk lamp for studying."),

                ("Notebook", "Stationery", 25000, 60,
                 "https://images.unsplash.com/photo-1531346878377-a5be20888e57?w=700",
                 "A versatile notebook."),

                ("Digital Camera", "Electronics", 3899000, 5,
                 "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=700",
                 "A camera for capturing special moments."),

                ("Power Bank", "Electronics", 299000, 24,
                 "https://images.unsplash.com/photo-1609091839311-d5365f9ff1c5?w=700",
                 "A power bank for traveling."),

                ("Fashion Glasses", "Accessories", 119000, 19,
                 "https://images.unsplash.com/photo-1511499767150-a48a237f0083?w=700",
                 "Glasses with a modern design.")
            ]

            con.executemany("""
                INSERT INTO products
                (name, category, price, stock, image, description)
                VALUES (?, ?, ?, ?, ?, ?)
            """, products)


# =========================
# LOGIN AND ACCESS CONTROL
# =========================

def get_user():
    if "user_id" not in session:
        return None

    with get_db() as con:
        return con.execute("""
            SELECT id, name, email, is_admin
            FROM users WHERE id = ?
        """, (session["user_id"],)).fetchone()


@app.context_processor
def inject_user():
    return {
        "user": get_user(),
        "cart_count": sum(session.get("cart", {}).values())
    }


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not get_user():
            flash("Please log in first.")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_user()

        if not user or not user["is_admin"]:
            flash("Administrator access only.")
            return redirect(url_for("index"))

        return func(*args, **kwargs)
    return wrapper


# =========================
# HOME PAGE
# =========================

@app.route("/")
def index():

    keyword = request.args.get("q", "")
    category = request.args.get("category", "")

    sql = "SELECT * FROM products WHERE stock > 0"
    args = []

    if keyword:
        sql += " AND name LIKE ?"
        args.append(f"%{keyword}%")

    if category:
        sql += " AND category = ?"
        args.append(category)

    sql += " ORDER BY id DESC"

    with get_db() as con:
        products = con.execute(sql, args).fetchall()

        categories = con.execute("""
            SELECT DISTINCT category
            FROM products ORDER BY category
        """).fetchall()

    return render_template(
        "index.html",
        products=products,
        categories=categories,
        keyword=keyword,
        selected=category
    )


# =========================
# REGISTRATION
# =========================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        try:
            with get_db() as con:
                con.execute("""
                    INSERT INTO users
                    (name, email, password)
                    VALUES (?, ?, ?)
                """, (
                    name,
                    email,
                    generate_password_hash(password)
                ))

            flash("Registration successful.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email address is already registered.")

    return render_template("auth.html", mode="register")


# =========================
# LOGIN
# =========================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        with get_db() as con:
            user = con.execute("""
                SELECT * FROM users WHERE email = ?
            """, (email,)).fetchone()

        if user and check_password_hash(
            user["password"], password
        ):

            session.clear()
            session["user_id"] = user["id"]
            session["cart"] = {}

            if user["is_admin"]:
                return redirect(url_for("admin"))

            return redirect(url_for("index"))

        flash("Incorrect email or password.")

    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("index"))


# =========================
# SHOPPING CART
# =========================

@app.route("/cart")
def cart():

    cart_data = session.get("cart", {})
    items = []
    total = 0

    with get_db() as con:

        for pid, qty in cart_data.items():

            product = con.execute("""
                SELECT * FROM products WHERE id = ?
            """, (pid,)).fetchone()

            if product:
                subtotal = product["price"] * qty
                total += subtotal

                items.append({
                    "product": product,
                    "qty": qty,
                    "subtotal": subtotal
                })

    return render_template(
        "cart.html",
        items=items,
        total=total
    )


@app.route("/cart/add/<int:pid>", methods=["POST"])
def add_cart(pid):

    with get_db() as con:
        product = con.execute("""
            SELECT * FROM products WHERE id = ?
        """, (pid,)).fetchone()

    if not product or product["stock"] < 1:
        flash("This product is unavailable.")
    else:
        cart = session.get("cart", {})
        key = str(pid)

        cart[key] = min(
            cart.get(key, 0) + 1,
            product["stock"]
        )

        session["cart"] = cart
        flash("Product successfully added to your cart.")

    return redirect(request.referrer or url_for("index"))


@app.route("/cart/update", methods=["POST"])
def update_cart():

    cart = {}

    with get_db() as con:

        for pid, qty in request.form.items():

            if not pid.isdigit():
                continue

            product = con.execute("""
                SELECT stock FROM products WHERE id = ?
            """, (pid,)).fetchone()

            if product and qty.isdigit() and int(qty) > 0:
                cart[pid] = min(int(qty), product["stock"])

    session["cart"] = cart

    return redirect(url_for("cart"))


# =========================
# CHECKOUT
# =========================

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():

    cart_data = session.get("cart", {})

    if not cart_data:
        return redirect(url_for("index"))

    items = []
    total = 0

    with get_db() as con:

        for pid, qty in cart_data.items():

            product = con.execute("""
                SELECT * FROM products WHERE id = ?
            """, (pid,)).fetchone()

            if not product or product["stock"] < qty:
                flash("Insufficient product stock.")
                return redirect(url_for("cart"))

            items.append((product, qty))
            total += product["price"] * qty

        if request.method == "POST":

            cursor = con.execute("""
                INSERT INTO orders (user_id, total)
                VALUES (?, ?)
            """, (session["user_id"], total))

            order_id = cursor.lastrowid

            for product, qty in items:

                con.execute("""
                    INSERT INTO order_items
                    (order_id, product_id, product_name,
                     quantity, price)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    order_id,
                    product["id"],
                    product["name"],
                    qty,
                    product["price"]
                ))

                con.execute("""
                    UPDATE products
                    SET stock = stock - ?
                    WHERE id = ?
                """, (qty, product["id"]))

            session["cart"] = {}

            return redirect(
                url_for("payment", oid=order_id)
            )

    return render_template(
        "checkout.html",
        items=items,
        total=total
    )


# =========================
# MIDTRANS PAYMENT
# =========================

@app.route("/payment/<int:oid>")
@login_required
def payment(oid):

    with get_db() as con:
        order = con.execute("""
            SELECT * FROM orders
            WHERE id = ? AND user_id = ?
        """, (oid, session["user_id"])).fetchone()

    if not order:
        return redirect(url_for("index"))

    return render_template(
        "payment.html",
        order=order,
        midtrans_ready=bool(
            midtransclient
            and os.environ.get("MIDTRANS_SERVER_KEY")
        ),
        midtrans_client_key=os.environ.get(
            "MIDTRANS_CLIENT_KEY", ""
        )
    )


@app.route("/api/payment-token/<int:oid>", methods=["POST"])
@login_required
def payment_token(oid):

    server_key = os.environ.get("MIDTRANS_SERVER_KEY")

    if not server_key or not midtransclient:
        return jsonify({
            "error": "Payment gateway is not configured."
        }), 400

    with get_db() as con:

        order = con.execute("""
            SELECT * FROM orders
            WHERE id = ? AND user_id = ?
        """, (oid, session["user_id"])).fetchone()

        items = con.execute("""
            SELECT * FROM order_items
            WHERE order_id = ?
        """, (oid,)).fetchall()

        user = con.execute("""
            SELECT * FROM users WHERE id = ?
        """, (session["user_id"],)).fetchone()

    if not order:
        return jsonify({"error": "Order not found."}), 404

    if order["status"] != "Pending Payment":
        return jsonify({
            "error": "This order is not awaiting payment."
        }), 400

    snap = midtransclient.Snap(
        is_production=False,
        server_key=server_key,
        client_key=os.environ.get("MIDTRANS_CLIENT_KEY", "")
    )

    params = {
        "transaction_details": {
            "order_id": f"NIZAAR-{oid}",
            "gross_amount": order["total"]
        },
        "customer_details": {
            "first_name": user["name"],
            "email": user["email"]
        },
        "item_details": [
            {
                "id": str(item["product_id"]),
                "price": item["price"],
                "quantity": item["quantity"],
                "name": item["product_name"][:50]
            }
            for item in items
        ]
    }

    try:
        result = snap.create_transaction(params)

        return jsonify({
            "token": result["token"],
            "redirect_url": result["redirect_url"]
        })

    except Exception:
        app.logger.exception("Midtrans error")
        return jsonify({
            "error": "Failed to create the payment transaction."
        }), 500


@app.route("/payment/notification", methods=["POST"])
def payment_notification():

    if not midtransclient:
        return "Payment gateway is unavailable", 400

    try:
        core = midtransclient.CoreApi(
            is_production=False,
            server_key=os.environ["MIDTRANS_SERVER_KEY"],
            client_key=os.environ.get("MIDTRANS_CLIENT_KEY", "")
        )

        data = request.get_json(force=True)
        result = core.transactions.notification(data)

        oid = int(
            result["order_id"].replace("NIZAAR-", "")
        )

        transaction_status = result["transaction_status"]
        fraud_status = result.get("fraud_status", "")

        if transaction_status == "settlement":
            new_status = "Paid"

        elif transaction_status == "capture" and fraud_status == "accept":
            new_status = "Paid"

        elif transaction_status in ("deny", "cancel", "expire"):
            new_status = "Failed"

        else:
            new_status = "Pending Payment"

        with get_db() as con:
            con.execute("""
                UPDATE orders SET status = ?
                WHERE id = ?
            """, (new_status, oid))

        return "OK", 200

    except Exception:
        app.logger.exception("Notification error")
        return "Invalid notification", 400


# =========================
# ORDER HISTORY
# =========================

@app.route("/orders")
@login_required
def orders():

    with get_db() as con:
        data = con.execute("""
            SELECT * FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
        """, (session["user_id"],)).fetchall()

    return render_template(
        "orders.html",
        orders=data
    )


# =========================
# ADMIN DASHBOARD
# =========================

@app.route("/admin")
@admin_required
def admin():

    with get_db() as con:

        products = con.execute("""
            SELECT * FROM products ORDER BY id DESC
        """).fetchall()

        orders = con.execute("""
            SELECT orders.*, users.name, users.email
            FROM orders
            JOIN users ON users.id = orders.user_id
            ORDER BY orders.id DESC
        """).fetchall()

        revenue = con.execute("""
            SELECT COALESCE(SUM(total), 0)
            FROM orders WHERE status = 'Paid'
        """).fetchone()[0]

        users = con.execute("""
            SELECT COUNT(*) FROM users WHERE is_admin = 0
        """).fetchone()[0]

    return render_template(
        "admin.html",
        products=products,
        orders=orders,
        revenue=revenue,
        users=users
    )


@app.route("/admin/product", methods=["POST"])
@admin_required
def save_product():

    data = (
        request.form["name"],
        request.form["category"],
        int(request.form["price"]),
        int(request.form["stock"]),
        request.form.get("image", ""),
        request.form.get("description", "")
    )

    with get_db() as con:
        con.execute("""
            INSERT INTO products
            (name, category, price, stock, image, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, data)

    flash("Product successfully added.")

    return redirect(url_for("admin"))


@app.route("/admin/product/delete/<int:pid>", methods=["POST"])
@admin_required
def delete_product(pid):

    with get_db() as con:
        con.execute("""
            DELETE FROM products WHERE id = ?
        """, (pid,))

    flash("Product successfully deleted.")

    return redirect(url_for("admin"))


@app.route("/admin/order/<int:oid>", methods=["POST"])
@admin_required
def update_order(oid):

    status = request.form.get("status")

    allowed = [
        "Pending Payment",
        "Paid",
        "Processing",
        "Shipped",
        "Completed",
        "Failed"
    ]

    if status not in allowed:
        return redirect(url_for("admin"))

    with get_db() as con:
        con.execute("""
            UPDATE orders SET status = ?
            WHERE id = ?
        """, (status, oid))

    return redirect(url_for("admin"))


# =========================
# RUN THE WEBSITE
# =========================

if __name__ == "__main__":

    init_db()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )