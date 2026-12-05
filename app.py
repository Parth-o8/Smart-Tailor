from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import date
import os
from models.db import init_db, add_reviews_table, add_work_gallery_table, get_db

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or os.urandom(32)

app.config['VERCEL'] = bool(os.environ.get('VERCEL'))

if app.config['VERCEL']:
    UPLOAD_FOLDER = os.path.join('/tmp', 'smarttailor-uploads')
else:
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


_db_initialized = False


@app.before_request
def initialize_database():
    global _db_initialized
    if not _db_initialized:
        init_db()
        add_reviews_table()
        add_work_gallery_table()
        _db_initialized = True


# -----------------------------------------------
# LOGIN REQUIRED DECORATOR
# -----------------------------------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# -----------------------------------------------
# HELPER: get avg rating for a shop
# Returns rounded float like 4.3 or None if no reviews
# -----------------------------------------------
def get_avg_rating(cursor, shop_id):
    cursor.execute(
        'SELECT AVG(rating) as avg, COUNT(*) as count FROM reviews WHERE shop_id = ?',
        (shop_id,)
    )
    # AVG() is a SQL aggregate function — calculates average of a column
    # COUNT() counts how many rows match
    result = cursor.fetchone()
    if result['count'] == 0:
        return None, 0
    return round(result['avg'], 1), result['count']
    # round(4.333, 1) → 4.3


# -----------------------------------------------
# HOME
# -----------------------------------------------
@app.route('/')
def home():
    return render_template('index.html')


# -----------------------------------------------
# REGISTER
# -----------------------------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name     = request.form['name']
        email    = request.form['email']
        password = request.form['password']
        role     = request.form['role']

        hashed_password = generate_password_hash(password)
        conn   = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute(
                'INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)',
                (name, email, hashed_password, role)
            )
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception:
            flash('Email already registered. Try logging in.', 'danger')
            return redirect(url_for('register'))
        finally:
            conn.close()

    return render_template('register.html')


# -----------------------------------------------
# LOGIN
# -----------------------------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email']
        password = request.form['password']

        conn   = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id']   = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            flash(f'Welcome back, {user["name"]}!', 'success')

            if user['role'] == 'tailor':
                return redirect(url_for('tailor_dashboard'))
            else:
                return redirect(url_for('customer_dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
            return redirect(url_for('login'))

    return render_template('login.html')


# -----------------------------------------------
# LOGOUT
# -----------------------------------------------
@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))


# -----------------------------------------------
# CUSTOMER DASHBOARD
# Now also fetches avg rating per shop
# -----------------------------------------------
@app.route('/customer/dashboard')
@login_required
def customer_dashboard():
    search_query = request.args.get('search', '')

    conn   = get_db()
    cursor = conn.cursor()

    if search_query:
        cursor.execute('''
            SELECT tailor_profiles.*, users.name as tailor_name
            FROM tailor_profiles
            JOIN users ON tailor_profiles.user_id = users.id
            WHERE shop_name LIKE ? OR location LIKE ?
        ''', (f'%{search_query}%', f'%{search_query}%'))
    else:
        cursor.execute('''
            SELECT tailor_profiles.*, users.name as tailor_name
            FROM tailor_profiles
            JOIN users ON tailor_profiles.user_id = users.id
        ''')

    raw_shops = cursor.fetchall()

    # For each shop, attach its average rating
    # We convert each row to a dict so we can add a new key to it
    # sqlite3.Row objects are read-only, so we use dict() to make them editable
    shops = []
    for shop in raw_shops:
        shop_dict = dict(shop)  # convert Row → regular Python dict
        avg, count = get_avg_rating(cursor, shop_dict['id'])
        shop_dict['avg_rating']    = avg
        shop_dict['review_count']  = count
        shops.append(shop_dict)

    conn.close()

    return render_template(
        'customer_dashboard.html',
        shops=shops,
        user_name=session['user_name'],
        search_query=search_query
    )


# -----------------------------------------------
# TAILOR DASHBOARD
# -----------------------------------------------
@app.route('/tailor/dashboard')
@login_required
def tailor_dashboard():
    conn   = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM tailor_profiles WHERE user_id = ?', (session['user_id'],))
    shop = cursor.fetchone()
    
    # Fetch work gallery items if shop exists
    work_items = []
    if shop:
        cursor.execute('SELECT * FROM work_gallery WHERE shop_id = ? ORDER BY created_at DESC', (shop['id'],))
        work_items = cursor.fetchall()
    
    conn.close()

    return render_template(
        'tailor_dashboard.html',
        shop=shop,
        work_items=work_items,
        user_name=session['user_name']
    )


# -----------------------------------------------
# EDIT SHOP
@app.route('/tailor/edit-shop', methods=['GET', 'POST'])
@login_required
def edit_shop():
    if session.get('user_role') != 'tailor':
        flash('Only tailors can edit shop profiles.', 'warning')
        return redirect(url_for('home'))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM tailor_profiles WHERE user_id = ?', (session['user_id'],))
    shop = cursor.fetchone()

    if not shop:
        conn.close()
        flash('Please create your shop profile first.', 'warning')
        return redirect(url_for('tailor_dashboard'))

    if request.method == 'POST':
        shop_name      = request.form['shop_name']
        location       = request.form['location']
        description    = request.form.get('description', '')
        image_filename = shop['image_filename']

        image = request.files.get('image')
        if image and image.filename != '':
            image_filename = f"shop_{session['user_id']}_{image.filename}"
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

        cursor.execute('''
            UPDATE tailor_profiles
            SET shop_name = ?, location = ?, description = ?, image_filename = ?
            WHERE id = ?
        ''', (shop_name, location, description, image_filename, shop['id']))
        conn.commit()
        conn.close()

        flash('Shop profile updated successfully!', 'success')
        return redirect(url_for('tailor_dashboard'))

    conn.close()
    return render_template('edit_shop.html', shop=shop, user_name=session['user_name'])


# -----------------------------------------------
# CREATE SHOP
# -----------------------------------------------
@app.route('/tailor/create-shop', methods=['POST'])
@login_required
def create_shop():
    shop_name   = request.form['shop_name']
    location    = request.form['location']
    description = request.form.get('description', '')

    image_filename = None
    image = request.files.get('image')
    if image and image.filename != '':
        image_filename = f"shop_{session['user_id']}_{image.filename}"
        image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

    conn   = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO tailor_profiles (user_id, shop_name, location, description, image_filename)
        VALUES (?, ?, ?, ?, ?)
    ''', (session['user_id'], shop_name, location, description, image_filename))
    conn.commit()
    conn.close()

    flash('Shop profile created successfully!', 'success')
    return redirect(url_for('tailor_dashboard'))


# -----------------------------------------------
# SHOP DETAIL PAGE
# -----------------------------------------------
@app.route('/shop/<int:shop_id>')
def shop_detail(shop_id):
    conn   = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT tailor_profiles.*, users.name as tailor_name
        FROM tailor_profiles
        JOIN users ON tailor_profiles.user_id = users.id
        WHERE tailor_profiles.id = ?
    ''', (shop_id,))
    shop = cursor.fetchone()

    if not shop:
        flash('Shop not found.', 'danger')
        return redirect(url_for('home'))

    # Get all reviews with reviewer names
    cursor.execute('''
        SELECT reviews.*, users.name as customer_name
        FROM reviews
        JOIN users ON reviews.customer_id = users.id
        WHERE reviews.shop_id = ?
        ORDER BY reviews.created_at DESC
    ''', (shop_id,))
    reviews = cursor.fetchall()

    # Average rating for this shop
    avg_rating, review_count = get_avg_rating(cursor, shop_id)

    # Can this customer leave a review?
    # Rules: must be logged in as customer + have a confirmed appointment + not already reviewed
    can_review       = False
    already_reviewed = False

    if session.get('user_role') == 'customer':

        # Check if already reviewed
        cursor.execute(
            'SELECT id FROM reviews WHERE customer_id = ? AND shop_id = ?',
            (session['user_id'], shop_id)
        )
        already_reviewed = cursor.fetchone() is not None
        # 'is not None' means a row was found — they already reviewed

        if not already_reviewed:
            # Check for a confirmed appointment
            cursor.execute('''
                SELECT id FROM appointments
                WHERE customer_id = ? AND shop_id = ? AND status = 'confirmed'
            ''', (session['user_id'], shop_id))
            has_confirmed = cursor.fetchone() is not None
            can_review = has_confirmed

    # Get tailor's work portfolio
    cursor.execute('''
        SELECT * FROM work_gallery
        WHERE shop_id = ?
        ORDER BY created_at DESC
    ''', (shop_id,))
    work_items = cursor.fetchall()

    conn.close()

    return render_template(
        'shop_detail.html',
        shop=shop,
        reviews=reviews,
        work_items=work_items,
        avg_rating=avg_rating,
        review_count=review_count,
        can_review=can_review,
        already_reviewed=already_reviewed,
        today=date.today().isoformat()
    )


# -----------------------------------------------
# BOOK APPOINTMENT
# -----------------------------------------------
@app.route('/shop/<int:shop_id>/book', methods=['POST'])
@login_required
def book_appointment(shop_id):
    appt_date = request.form['date']
    appt_time = request.form['time']
    notes     = request.form.get('notes', '')

    conn   = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO appointments (customer_id, shop_id, date, time, notes)
        VALUES (?, ?, ?, ?, ?)
    ''', (session['user_id'], shop_id, appt_date, appt_time, notes))
    conn.commit()
    conn.close()

    flash('Appointment booked! Waiting for tailor confirmation.', 'success')
    return redirect(url_for('shop_detail', shop_id=shop_id))


# -----------------------------------------------
# TAILOR APPOINTMENTS PAGE
# -----------------------------------------------
@app.route('/tailor/appointments')
@login_required
def tailor_appointments():
    conn   = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT id FROM tailor_profiles WHERE user_id = ?', (session['user_id'],))
    shop = cursor.fetchone()

    if not shop:
        flash('Please create your shop profile first.', 'warning')
        return redirect(url_for('tailor_dashboard'))

    cursor.execute('''
        SELECT appointments.*, users.name as customer_name
        FROM appointments
        JOIN users ON appointments.customer_id = users.id
        WHERE appointments.shop_id = ?
        ORDER BY appointments.date ASC, appointments.time ASC
    ''', (shop['id'],))

    appointments = cursor.fetchall()
    conn.close()

    return render_template('appointments.html', appointments=appointments)


# -----------------------------------------------
# UPDATE APPOINTMENT STATUS
# -----------------------------------------------
@app.route('/appointment/<int:appt_id>/update', methods=['POST'])
@login_required
def update_appointment(appt_id):
    new_status = request.form['status']

    conn   = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE appointments SET status = ? WHERE id = ?',
        (new_status, appt_id)
    )
    conn.commit()
    conn.close()

    flash(f'Appointment {new_status} successfully.', 'success')
    return redirect(url_for('tailor_appointments'))


# -----------------------------------------------
# SUBMIT REVIEW  ← NEW
# -----------------------------------------------
@app.route('/shop/<int:shop_id>/review', methods=['POST'])
@login_required
def submit_review(shop_id):
    rating  = request.form['rating']   # will be "1" to "5" as string
    comment = request.form.get('comment', '')

    conn   = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute('''
            INSERT INTO reviews (customer_id, shop_id, rating, comment)
            VALUES (?, ?, ?, ?)
        ''', (session['user_id'], shop_id, int(rating), comment))
        # int(rating) converts the string "4" to integer 4

        conn.commit()
        flash('Thank you for your review!', 'success')

    except Exception:
        # UNIQUE constraint triggers if customer already reviewed this shop
        flash('You have already reviewed this shop.', 'warning')

    finally:
        conn.close()

    return redirect(url_for('shop_detail', shop_id=shop_id))



# -----------------------------------------------
# MY APPOINTMENTS (Customer)  ← NEW
# Shows all bookings made by the logged-in customer
# -----------------------------------------------
@app.route('/my-appointments')
@login_required
def my_appointments():

    conn   = get_db()
    cursor = conn.cursor()

    # Multiple JOINs — pulling from 3 tables at once
    # appointments → has the booking details
    # tailor_profiles → has the shop name and shop_id
    # users (aliased as tailor_user) → has the tailor's name
    #
    # Why alias? We're joining 'users' table but we already have
    # a session user. To avoid confusion, we alias it as 'tailor_user'
    cursor.execute('''
        SELECT
            appointments.*,
            tailor_profiles.shop_name,
            tailor_profiles.id as shop_id,
            users.name as tailor_name
        FROM appointments
        JOIN tailor_profiles ON appointments.shop_id = tailor_profiles.id
        JOIN users ON tailor_profiles.user_id = users.id
        WHERE appointments.customer_id = ?
        ORDER BY appointments.date DESC, appointments.time DESC
    ''', (session['user_id'],))
    # ORDER BY date DESC → most recent appointments shown first

    appointments = cursor.fetchall()
    conn.close()

    return render_template('my_appointments.html', appointments=appointments)


# -----------------------------------------------
# CANCEL APPOINTMENT (Customer)  ← NEW
# Customer cancels their own pending booking
# -----------------------------------------------
@app.route('/my-appointments/<int:appt_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(appt_id):

    conn   = get_db()
    cursor = conn.cursor()

    # Safety check — make sure this appointment actually belongs
    # to the logged-in customer, not someone else
    # Never trust the URL alone — always verify ownership in DB
    cursor.execute(
        'SELECT id FROM appointments WHERE id = ? AND customer_id = ? AND status = "pending"',
        (appt_id, session['user_id'])
    )
    appt = cursor.fetchone()

    if appt:
        cursor.execute(
            'UPDATE appointments SET status = "cancelled" WHERE id = ?',
            (appt_id,)
        )
        conn.commit()
        flash('Appointment cancelled successfully.', 'info')
    else:
        # Either wrong owner or not pending — reject silently with message
        flash('Could not cancel this appointment.', 'danger')

    conn.close()
    return redirect(url_for('my_appointments'))

# -----------------------------------------------
# ADD WORK / PORTFOLIO  ← NEW
# Tailor uploads work images with descriptions
# -----------------------------------------------
@app.route('/tailor/add-work', methods=['POST'])
@login_required
def add_work():
    if session.get('user_role') != 'tailor':
        flash('Only tailors can upload work.', 'warning')
        return redirect(url_for('home'))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM tailor_profiles WHERE user_id = ?', (session['user_id'],))
    shop = cursor.fetchone()

    if not shop:
        conn.close()
        flash('Please create your shop profile first.', 'warning')
        return redirect(url_for('tailor_dashboard'))

    description = request.form.get('description', '')
    image = request.files.get('image')

    if not image or image.filename == '':
        flash('Please select an image to upload.', 'danger')
        return redirect(url_for('tailor_dashboard'))

    # Save image with unique filename
    image_filename = f"work_{shop['id']}_{image.filename}"
    work_uploads = os.path.join(app.config['UPLOAD_FOLDER'], 'work')
    os.makedirs(work_uploads, exist_ok=True)
    image.save(os.path.join(work_uploads, image_filename))

    # Save to database
    cursor.execute('''
        INSERT INTO work_gallery (shop_id, image_filename, description)
        VALUES (?, ?, ?)
    ''', (shop['id'], image_filename, description))
    conn.commit()
    conn.close()

    flash('Work uploaded successfully!', 'success')
    return redirect(url_for('tailor_dashboard'))


# -----------------------------------------------
# DELETE WORK  ← NEW
# Tailor removes work from portfolio
# -----------------------------------------------
@app.route('/tailor/delete-work/<int:work_id>', methods=['POST'])
@login_required
def delete_work(work_id):
    if session.get('user_role') != 'tailor':
        flash('Only tailors can delete work.', 'warning')
        return redirect(url_for('home'))

    conn = get_db()
    cursor = conn.cursor()

    # Verify work belongs to this tailor's shop
    cursor.execute('SELECT id FROM tailor_profiles WHERE user_id = ?', (session['user_id'],))
    shop = cursor.fetchone()

    cursor.execute('SELECT * FROM work_gallery WHERE id = ? AND shop_id = ?', (work_id, shop['id']))
    work = cursor.fetchone()

    if work:
        # Delete image file
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], 'work', work['image_filename'])
        if os.path.exists(image_path):
            os.remove(image_path)

        # Delete from database
        cursor.execute('DELETE FROM work_gallery WHERE id = ?', (work_id,))
        conn.commit()
        flash('Work deleted successfully.', 'info')
    else:
        flash('Could not delete this work.', 'danger')

    conn.close()
    return redirect(url_for('tailor_dashboard'))

# -----------------------------------------------
# RUN APP
# -----------------------------------------------
if __name__ == '__main__':
    init_db()
    add_reviews_table()  # safe to call — uses CREATE TABLE IF NOT EXISTS
    add_work_gallery_table()  # safe to call — uses CREATE TABLE IF NOT EXISTS
    app.run(debug=True)
