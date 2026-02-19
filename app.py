from flask import Flask, render_template, request, redirect, session
import sqlite3

app = Flask(__name__)
app.secret_key = "secretkey"

ADMIN_UPI_ID = "admin@upi"


# ---------------- DATABASE CONNECTION ----------------
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


# ---------------- HOME PAGE ----------------
@app.route("/")
def home():
    return render_template("login.html")


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, password)
        ).fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect("/admin_dashboard")
            elif user["role"] == "customer":
                return redirect("/customer_dashboard")
            elif user["role"] == "delivery":
                return redirect("/delivery_dashboard")

    return render_template("login.html")


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ================= ADMIN SECTION =================

@app.route("/admin_dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect("/")

    conn = get_db_connection()
    items = conn.execute("SELECT * FROM items").fetchall()
    conn.close()

    return render_template("admin_dashboard.html", items=items)


@app.route("/add_item", methods=["POST"])
def add_item():
    if session.get("role") != "admin":
        return redirect("/")

    name = request.form["name"]
    price = request.form["price"]
    description = request.form["description"]

    conn = get_db_connection()
    conn.execute(
        "INSERT INTO items (name, price, description) VALUES (?, ?, ?)",
        (name, price, description),
    )
    conn.commit()
    conn.close()

    return redirect("/admin_dashboard")


@app.route("/delete_item/<int:id>")
def delete_item(id):
    if session.get("role") != "admin":
        return redirect("/")

    conn = get_db_connection()
    conn.execute("DELETE FROM items WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/admin_dashboard")


# ---------------- VIEW ORDERS ----------------
@app.route("/admin_orders")
def admin_orders():
    if session.get("role") != "admin":
        return redirect("/")

    conn = get_db_connection()

    orders = conn.execute("""
    SELECT orders.id,
           users.name AS customer_name,
           orders.total_price,
           orders.status,
           orders.payment_method,
           orders.payment_status,
           delivery.name AS delivery_name
    FROM orders
    JOIN users ON orders.user_id = users.id
    LEFT JOIN users AS delivery
           ON orders.delivery_id = delivery.id
""").fetchall()

    delivery_boys = conn.execute(
        "SELECT * FROM users WHERE role='delivery'"
    ).fetchall()

    conn.close()

    return render_template(
        "admin_orders.html",
        orders=orders,
        delivery_boys=delivery_boys
    )


# ---------------- ASSIGN DELIVERY (FIXED) ----------------
@app.route("/assign_delivery/<int:order_id>", methods=["POST"])
def assign_delivery(order_id):
    if session.get("role") != "admin":
        return redirect("/")

    delivery_id = request.form["delivery_id"]

    conn = get_db_connection()
    conn.execute("""
        UPDATE orders
        SET delivery_id=?, status='Assigned'
        WHERE id=?
    """, (delivery_id, order_id))

    conn.commit()
    conn.close()

    return redirect("/admin_orders")


# ---------------- MANAGE DELIVERY BOYS ----------------
@app.route("/manage_delivery")
def manage_delivery():
    if session.get("role") != "admin":
        return redirect("/")

    conn = get_db_connection()
    delivery_boys = conn.execute(
        "SELECT * FROM users WHERE role='delivery'"
    ).fetchall()
    conn.close()

    return render_template("manage_delivery.html", delivery_boys=delivery_boys)


@app.route("/add_delivery", methods=["POST"])
def add_delivery():
    if session.get("role") != "admin":
        return redirect("/")

    name = request.form["name"]
    email = request.form["email"]
    password = request.form["password"]

    conn = get_db_connection()
    conn.execute(
        "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
        (name, email, password, "delivery")
    )
    conn.commit()
    conn.close()

    return redirect("/manage_delivery")


@app.route("/delete_delivery/<int:id>")
def delete_delivery(id):
    if session.get("role") != "admin":
        return redirect("/")

    conn = get_db_connection()
    conn.execute("DELETE FROM users WHERE id=? AND role='delivery'", (id,))
    conn.commit()
    conn.close()

    return redirect("/manage_delivery")


# ================= CUSTOMER SECTION =================

@app.route("/customer_dashboard")
def customer_dashboard():
    if session.get("role") != "customer":
        return redirect("/")

    search = request.args.get("search")

    conn = get_db_connection()

    if search:
        items = conn.execute(
            "SELECT * FROM items WHERE name LIKE ?",
            ('%' + search + '%',)
        ).fetchall()
    else:
        items = conn.execute("SELECT * FROM items").fetchall()

    conn.close()

    return render_template("customer_dashboard.html", items=items)


@app.route("/add_to_cart/<int:item_id>")
def add_to_cart(item_id):
    if session.get("role") != "customer":
        return redirect("/")

    user_id = session["user_id"]
    conn = get_db_connection()

    existing = conn.execute(
        "SELECT * FROM cart WHERE user_id=? AND item_id=?",
        (user_id, item_id)
    ).fetchone()

    if existing:
        conn.execute(
            "UPDATE cart SET quantity = quantity + 1 WHERE id=?",
            (existing["id"],)
        )
    else:
        conn.execute(
            "INSERT INTO cart (user_id, item_id, quantity) VALUES (?, ?, ?)",
            (user_id, item_id, 1)
        )

    conn.commit()
    conn.close()

    return redirect("/customer_dashboard")


@app.route("/cart")
def view_cart():
    if session.get("role") != "customer":
        return redirect("/")

    user_id = session["user_id"]
    conn = get_db_connection()

    cart_items = conn.execute("""
        SELECT cart.id, items.name, items.price, cart.quantity
        FROM cart
        JOIN items ON cart.item_id = items.id
        WHERE cart.user_id=?
    """, (user_id,)).fetchall()

    total = sum(item["price"] * item["quantity"] for item in cart_items)

    conn.close()

    return render_template("cart.html", cart_items=cart_items, total=total)


@app.route("/remove_from_cart/<int:id>")
def remove_from_cart(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM cart WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/cart")


@app.route("/checkout", methods=["POST"])
def checkout():
    if session.get("role") != "customer":
        return redirect("/")

    user_id = session["user_id"]
    address = request.form["address"]
    phone = request.form["phone"]
    payment_method = request.form["payment_method"]

    conn = get_db_connection()

    cart_items = conn.execute("""
        SELECT items.id, items.price, cart.quantity
        FROM cart
        JOIN items ON cart.item_id = items.id
        WHERE cart.user_id=?
    """, (user_id,)).fetchall()

    total = sum(item["price"] * item["quantity"] for item in cart_items)

    payment_status = "Pending"

    cursor = conn.execute("""
        INSERT INTO orders 
        (user_id, total_price, status, address, phone, payment_method, payment_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, total, "Pending", address, phone, payment_method, payment_status))

    order_id = cursor.lastrowid

    for item in cart_items:
        conn.execute(
            "INSERT INTO order_items (order_id, item_id, quantity) VALUES (?, ?, ?)",
            (order_id, item["id"], item["quantity"])
        )

    conn.execute("DELETE FROM cart WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

    return """
    <script>
    alert("Order Placed Successfully!");
    window.location.href='/customer_dashboard';
    </script>
    """


# ================= DELIVERY SECTION =================

@app.route("/delivery_dashboard")
def delivery_dashboard():
    if session.get("role") != "delivery":
        return redirect("/")

    delivery_id = session["user_id"]
    conn = get_db_connection()

    orders = conn.execute("""
        SELECT orders.id, users.name, orders.total_price, 
               orders.status, orders.address, orders.phone
        FROM orders
        JOIN users ON orders.user_id = users.id
        WHERE orders.delivery_id=?
    """, (delivery_id,)).fetchall()

    conn.close()

    return render_template("delivery_dashboard.html", orders=orders)


@app.route("/mark_delivered/<int:order_id>")
def mark_delivered(order_id):
    if session.get("role") != "delivery":
        return redirect("/")

    conn = get_db_connection()

    conn.execute("""
        UPDATE orders
        SET status='Delivered',
            payment_status='Paid'
        WHERE id=?
    """, (order_id,))

    conn.commit()
    conn.close()

    return redirect("/delivery_dashboard")


# ---------------- RUN APP ----------------
if __name__ == "__main__":
    app.run(debug=True)