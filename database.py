import sqlite3
import datetime

DB_PATH = "bot_database.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. Users table (enhanced with referral and won tracking)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            phone TEXT,
            tries INTEGER DEFAULT 3,
            last_played TEXT,
            referred_by INTEGER,
            referrals_count INTEGER DEFAULT 0,
            sub1_bonus INTEGER DEFAULT 0,
            sub2_bonus INTEGER DEFAULT 0,
            has_won INTEGER DEFAULT 0
        )
    ''')

    # 2. Winners table (enhanced tracking)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS winners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            win_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            win_type TEXT,
            notified_admin TEXT,
            FOREIGN KEY(user_id) REFERENCES users(user_id)
        )
    ''')

    # 3. Settings table (enhanced centralized settings)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    
    # Default settings
    defaults = [
        ('win_probability', '0.05'),
        ('daily_tries', '3'),
        ('sub1_url', 'https://t.me/phytondasturlar'),
        ('sub2_url', 'https://t.me/+PxvDnz8U514yOWZi'),
        ('sub3_url', ''), # Default empty for 3rd channel
        ('last_notified_admin', 'ucerll')
    ]
    cursor.executemany("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", defaults)

    # Migration: Add sub3_bonus to users table if it doesn't exist
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN sub3_bonus INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass # Already exists

    # 4. Admins table for telegram chat mapping
    cursor.execute("CREATE TABLE IF NOT EXISTS admins (username TEXT PRIMARY KEY, chat_id INTEGER)")

    conn.commit()
    conn.close()

def add_user(user_id: int, first_name: str, username: str, referred_by: int = None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    existing = cursor.fetchone()
    
    if not existing:
        cursor.execute(
            "INSERT INTO users (user_id, first_name, username, referred_by) VALUES (?, ?, ?, ?)",
            (user_id, first_name, username, referred_by)
        )
        if referred_by and referred_by != user_id:
            cursor.execute("UPDATE users SET tries = tries + 1, referrals_count = referrals_count + 1 WHERE user_id = ?", (referred_by,))
        conn.commit()
    else:
        cursor.execute("UPDATE users SET first_name = ?, username = ? WHERE user_id = ?", (first_name, username, user_id))
        conn.commit()
    conn.close()

def get_user(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def update_phone(user_id: int, phone: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET phone = ? WHERE user_id = ?", (phone, user_id))
    conn.commit()
    conn.close()

def get_setting(key: str, default: str = ""):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else default

def set_setting(key: str, value: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()

def try_play(user_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    today = datetime.date.today().isoformat()
    cursor.execute("SELECT tries, last_played FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    
    if not row: return False
    tries, last_played = row
    
    # Daily reset logic
    if last_played != today:
        max_tries = int(get_setting("daily_tries", "3"))
        cursor.execute("UPDATE users SET tries = ?, last_played = ?, sub1_bonus=0, sub2_bonus=0, sub3_bonus=0 WHERE user_id = ?", (max_tries, today, user_id))
        tries = max_tries
        conn.commit()

    if tries > 0:
        cursor.execute("UPDATE users SET tries = tries - 1 WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        return True
    
    conn.close()
    return False

def add_winner(user_id: int, win_type: str = "gift"):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get next admin to notify
    last_admin = get_setting("last_notified_admin", "ucerll")
    next_admin = "uzbekiza" if last_admin == "ucerll" else "ucerll"
    
    cursor.execute("INSERT INTO winners (user_id, win_type, notified_admin) VALUES (?, ?, ?)", (user_id, win_type, last_admin))
    cursor.execute("UPDATE users SET has_won = 1 WHERE user_id = ?", (user_id,))
    set_setting("last_notified_admin", next_admin)
    
    win_row_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return win_row_id, last_admin

def get_stats():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM winners")
    total_winners = cursor.fetchone()[0]
    conn.close()
    return total_users, total_winners

def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = [row[0] for row in cursor.fetchall()]
    conn.close()
    return users

def get_all_winners():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT w.*, u.first_name, u.username, u.phone 
        FROM winners w 
        JOIN users u ON w.user_id = u.user_id
        ORDER BY w.win_date DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def set_admin_id(username: str, chat_id: int):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO admins (username, chat_id) VALUES (?, ?)", (username, chat_id))
    conn.commit()
    conn.close()

def get_admin_id(username: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id FROM admins WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None

def give_bonus_tries(user_id: int, sub_num: int):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if sub_num == 1:
        cursor.execute("UPDATE users SET tries = tries + 3, sub1_bonus = 1 WHERE user_id = ?", (user_id,))
    elif sub_num == 2:
        cursor.execute("UPDATE users SET tries = tries + 3, sub2_bonus = 1 WHERE user_id = ?", (user_id,))
    elif sub_num == 3:
        cursor.execute("UPDATE users SET tries = tries + 3, sub3_bonus = 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
