from flask import Flask, render_template, request, redirect, url_for, flash, session
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime, date
from flask_mail import Mail, Message

app = Flask(__name__)
app.secret_key = "super_secret_key"

# -----------------------------
# MongoDB Connection
# -----------------------------
client = MongoClient("mongodb://localhost:27017/")
db = client["restaurant_db"]

users_collection = db["users"]
bookings_collection = db["bookings"]

# -----------------------------
# EMAIL CONFIGURATION
# -----------------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'yourgmail@gmail.com'   # 🔴 CHANGE
app.config['MAIL_PASSWORD'] = 'your_app_password'     # 🔴 CHANGE

mail = Mail(app)

# =====================================================
# LOGIN
# =====================================================
@app.route("/")
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = users_collection.find_one({
            "email": email,
            "password": password
        })

        if user:
            session["user_id"] = str(user["_id"])
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            flash("Login Successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid Email or Password", "danger")

    return render_template("login.html")

# =====================================================
# REGISTER
# =====================================================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        if users_collection.find_one({"email": email}):
            flash("Email already registered!", "danger")
            return redirect(url_for("register"))

        users_collection.insert_one({
            "name": name,
            "email": email,
            "password": password
        })

        flash("Registration Successful! Please Login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

# =====================================================
# DASHBOARD
# =====================================================
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("dashboard.html", username=session["user_name"])

# =====================================================
# PROFILE
# =====================================================
@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user = users_collection.find_one({
        "_id": ObjectId(session["user_id"])
    })

    if not user:
        flash("User not found!", "danger")
        return redirect(url_for("dashboard"))

    return render_template("profile.html", user=user)

# =====================================================
# CHANGE PASSWORD
# =====================================================
@app.route("/change_password", methods=["GET", "POST"])
def change_password():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        new_password = request.form.get("new_password")

        if not new_password:
            flash("Password cannot be empty!", "danger")
            return redirect(url_for("change_password"))

        users_collection.update_one(
            {"_id": ObjectId(session["user_id"])},
            {"$set": {"password": new_password}}
        )

        flash("Password Updated Successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("change_password.html")

# =====================================================
# ALL RESTAURANTS (Fix for BuildError)
# =====================================================
@app.route("/all_restaurants")
def all_restaurants():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("all_restaurants.html")

# =====================================================
# BOOK TABLE
# =====================================================
@app.route("/book_table/<restaurant_name>", methods=["GET", "POST"])
def book_table(restaurant_name):

    if "user_id" not in session:
        return redirect(url_for("login"))

    restaurant_name_clean = restaurant_name.replace("+", " ").strip()

    if request.method == "POST":

        guests = request.form.get("guests")
        booking_date = request.form.get("booking_date")
        booking_time = request.form.get("booking_time")

        if not guests:
            flash("Please select number of guests", "danger")
            return redirect(request.url)

        booking_data = {
            "user_id": session["user_id"],
            "restaurant_name": restaurant_name_clean,
            "booking_date": booking_date,
            "booking_time": booking_time,
            "guests": int(guests),
            "created_at": datetime.now(),
            "payment_status": "Pending",
            "payment_amount": 0,
            "payment_date": None
        }

        booking_id = bookings_collection.insert_one(booking_data).inserted_id

        return redirect(url_for("payment", booking_id=str(booking_id)))

    return render_template(
        "book_table.html",
        restaurant_name=restaurant_name_clean,
        today=date.today()
    )

# =====================================================
# PAYMENT
# =====================================================
@app.route("/payment/<booking_id>", methods=["GET", "POST"])
def payment(booking_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    try:
        booking = bookings_collection.find_one({
            "_id": ObjectId(booking_id),
            "user_id": session["user_id"]  # Security check
        })
    except:
        booking = None

    if not booking:
        flash("Booking not found!", "danger")
        return redirect(url_for("dashboard"))

    # Prevent double payment
    if booking.get("payment_status") == "Paid":
        flash("Payment already completed for this booking.", "info")
        return redirect(url_for("dashboard"))

    guests = booking.get("guests", 1)
    amount = guests * 50

    if request.method == "POST":

        # Update payment in DB
        bookings_collection.update_one(
            {"_id": ObjectId(booking_id)},
            {
                "$set": {
                    "payment_status": "Paid",
                    "payment_amount": amount,
                    "payment_date": datetime.now()
                }
            }
        )

        # Send confirmation email safely
        try:
            msg = Message(
                subject="Payment Successful - GourmetBook",
                sender=app.config['MAIL_USERNAME'],
                recipients=[session.get("user_email")]
            )

            msg.body = f"""
Hello {session['user_name']},

Your payment was successful!

Restaurant: {booking['restaurant_name']}
Date: {booking['booking_date']}
Time: {booking['booking_time']}
Guests: {booking['guests']}
Amount Paid: ₹{amount}

Your table is successfully booked.

Thank you for choosing GourmetBook!
            """

            mail.send(msg)

        except Exception as e:
            print("Email sending failed:", e)

        flash("Payment Successful! Confirmation email sent.", "success")
        return redirect(url_for("dashboard"))

    return render_template("payment.html", booking=booking, amount=amount)

# =====================================================
# LOGOUT
# =====================================================
@app.route("/logout")
def logout():
    session.clear()
    flash("Logged Out Successfully!", "success")
    return redirect(url_for("login"))

# =====================================================
# RUN
# =====================================================
if __name__ == "__main__":
    app.run(debug=True)