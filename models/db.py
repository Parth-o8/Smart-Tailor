import os
import sqlite3

DATABASE = (
    os.path.join('/tmp', 'smarttailor.db')
    if os.environ.get('VERCEL')
    else 'database.db'
)


def get_db():
    """Opens a connection to the database."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Creates all tables if they don't exist yet."""
    conn   = get_db()
    cursor = conn.cursor()

    # TABLE 1: users
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            name     TEXT NOT NULL,
            email    TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role     TEXT NOT NULL
        )
    ''')

    # TABLE 2: tailor_profiles
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tailor_profiles (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER NOT NULL,
            shop_name      TEXT NOT NULL,
            location       TEXT NOT NULL,
            description    TEXT,
            image_filename TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # TABLE 3: appointments
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            shop_id     INTEGER NOT NULL,
            date        TEXT NOT NULL,
            time        TEXT NOT NULL,
            notes       TEXT,
            status      TEXT DEFAULT 'pending',
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES users(id),
            FOREIGN KEY (shop_id)     REFERENCES tailor_profiles(id)
        )
    ''')

    # TABLE 4: reviews
    # -----------------------------------------------
    # Stores customer ratings + comments for shops
    # UNIQUE(customer_id, shop_id) means one customer
    # can only review the same shop once
    # -----------------------------------------------
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            shop_id     INTEGER NOT NULL,
            rating      INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            -- CHECK constraint: database itself rejects invalid ratings
            comment     TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(customer_id, shop_id),
            -- This prevents a customer from reviewing the same shop twice
            -- If they try, the INSERT will fail with a UNIQUE constraint error
            FOREIGN KEY (customer_id) REFERENCES users(id),
            FOREIGN KEY (shop_id)     REFERENCES tailor_profiles(id)
        )
    ''')

    conn.commit()
    conn.close()
    print("Database initialized successfully!")


def add_reviews_table():
    """Kept for backward compatibility if database.db already exists."""
    conn   = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            shop_id     INTEGER NOT NULL,
            rating      INTEGER NOT NULL,
            comment     TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(customer_id, shop_id),
            FOREIGN KEY (customer_id) REFERENCES users(id),
            FOREIGN KEY (shop_id)     REFERENCES tailor_profiles(id)
        )
    ''')
    conn.commit()
    conn.close()


def add_work_gallery_table():
    """Create work_gallery table for tailor portfolio images."""
    conn   = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS work_gallery (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id          INTEGER NOT NULL,
            image_filename   TEXT NOT NULL,
            description      TEXT,
            created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (shop_id) REFERENCES tailor_profiles(id) ON DELETE CASCADE
        )
    ''')
    conn.commit()
    conn.close()
