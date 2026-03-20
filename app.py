from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
import qrcode
import os

app = Flask(__name__)
app.secret_key = "subscription_secret_key"

DB_HOST = "localhost"
DB_USER = "root"
DB_PASSWORD = ""
DB_NAME = "subscription_engine"

UPI_ID = "subspro@upi"
PAYEE_NAME = "SubsPro"

apps_data = [
    {"name": "Prime Video", "icon": "🎬", "desc": "Movies, originals, and TV shows"},
    {"name": "Aha", "icon": "📺", "desc": "Telugu movies and web series"},
    {"name": "Disney+ Hotstar", "icon": "⭐", "desc": "Sports, movies, and entertainment"},
    {"name": "YouTube Premium", "icon": "▶️", "desc": "Ad-free videos and music"},
    {"name": "Netflix", "icon": "🎞️", "desc": "Trending movies and global series"},
    {"name": "Spotify", "icon": "🎵", "desc": "Unlimited music streaming"},
]


def get_db():
    return mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME
    )


def generate_upi_qr(plan_name, price):
    upi_link = f"upi://pay?pa={UPI_ID}&pn={PAYEE_NAME}&am={price}&cu=INR&tn={plan_name} Plan Subscription"

    qr = qrcode.make(upi_link)

    qr_folder = os.path.join("static", "qr_codes")
    os.makedirs(qr_folder, exist_ok=True)

    safe_name = plan_name.lower().replace(" ", "_")
    file_name = f"{safe_name}_{int(float(price))}.png"
    file_path = os.path.join(qr_folder, file_name)

    qr.save(file_path)

    return f"qr_codes/{file_name}"


@app.route('/')
def home():
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        db = get_db()
        cursor = db.cursor()

        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        existing_user = cursor.fetchone()

        if existing_user:
            flash('Username already exists!', 'danger')
            cursor.close()
            db.close()
            return redirect(url_for('register'))

        cursor.execute(
            "INSERT INTO users (username, password) VALUES (%s, %s)",
            (username, password)
        )
        db.commit()

        cursor.close()
        db.close()

        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE username = %s AND password = %s",
            (username, password)
        )
        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user:
            session['user'] = user['username']
            session['user_id'] = user['id']
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')

    return render_template('login.html')


@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    return render_template('dashboard.html', user=session['user'], apps=apps_data)


@app.route('/plans')
def plans_page():
    if 'user' not in session:
        return redirect(url_for('login'))

    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM plans")
    plans = cursor.fetchall()
    cursor.close()
    db.close()

    return render_template('plans.html', plans=plans)

@app.route('/payment/<int:plan_id>', methods=['GET', 'POST'])
def payment(plan_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM plans WHERE id = %s", (plan_id,))
    plan = cursor.fetchone()

    if not plan:
        cursor.close()
        db.close()
        flash('Plan not found', 'danger')
        return redirect(url_for('plans_page'))

    qr_image = generate_upi_qr(plan['plan_name'], plan['price'])

    if request.method == 'POST':
        payment_method = request.form['payment_method']

        if payment_method == "UPI":
            upi_id = request.form.get('upi_id')
            if not upi_id:
                flash('Please enter UPI ID', 'danger')
                cursor.close()
                db.close()
                return render_template('payment.html', plan=plan, qr_image=qr_image)

        elif payment_method == "Card":
            card_name = request.form.get('card_name')
            card_number = request.form.get('card_number')
            expiry_date = request.form.get('expiry_date')
            cvv = request.form.get('cvv')

            if not card_name or not card_number or not expiry_date or not cvv:
                flash('Please fill all card details', 'danger')
                cursor.close()
                db.close()
                return render_template('payment.html', plan=plan, qr_image=qr_image)

        elif payment_method == "Net Banking":
            bank_name = request.form.get('bank_name')
            account_holder = request.form.get('account_holder')
            account_number = request.form.get('account_number')
            ifsc_code = request.form.get('ifsc_code')

            if not bank_name or not account_holder or not account_number or not ifsc_code:
                flash('Please fill all net banking details', 'danger')
                cursor.close()
                db.close()
                return render_template('payment.html', plan=plan, qr_image=qr_image)

        elif payment_method == "QR Code Scan":
            pass

        cursor.execute(
            """
            INSERT INTO subscriptions (user_id, plan_id, payment_method, payment_status)
            VALUES (%s, %s, %s, %s)
            """,
            (session['user_id'], plan_id, payment_method, 'Paid')
        )
        db.commit()

        cursor.close()
        db.close()

        flash(f"Payment successful for {plan['plan_name']} plan", 'success')
        return redirect(url_for('history'))

    cursor.close()
    db.close()
    return render_template('payment.html', plan=plan, qr_image=qr_image)


@app.route('/profile')
def profile():
    if 'user' not in session:
        return redirect(url_for('login'))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
    user_data = cursor.fetchone()

    cursor.close()
    db.close()

    return render_template('profile.html', user=session['user'], user_data=user_data)


@app.route('/history')
def history():
    if 'user' not in session:
        return redirect(url_for('login'))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT s.id, p.plan_name, p.price, s.payment_method, s.payment_status, s.subscribed_at
        FROM subscriptions s
        JOIN plans p ON s.plan_id = p.id
        WHERE s.user_id = %s
        ORDER BY s.subscribed_at DESC
    """, (session['user_id'],))

    history = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template('history.html', history=history)


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))


if __name__ == '__main__':
    app.run(debug=True)