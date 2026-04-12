import sqlite3
import hashlib

DB = "users.db"

def hash_pass(password):
    return hashlib.sha256(password.encode()).hexdigest()

conn = sqlite3.connect(DB)
c = conn.cursor()

# ---------------- USERS TABLE ----------------
c.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL,
    favorites TEXT DEFAULT '[]',
    rank INTEGER DEFAULT 0,
    last_login DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

# ---------------- GAMES TABLE ----------------
c.execute("""
CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    img TEXT,
    type TEXT NOT NULL,
    play_count INTEGER DEFAULT 0,
    last_played DATETIME
)
""")

# ---------------- LOGIN HISTORY ----------------
c.execute("""
CREATE TABLE IF NOT EXISTS login_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    login_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    ip_address TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
""")

# ---------------- FAVORITE LOG ----------------
c.execute("""
CREATE TABLE IF NOT EXISTS favorite_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(game_id) REFERENCES games(id)
)
""")

# ---------------- SAMPLE USERS ----------------
users = [
    ("admin", hash_pass("admin123"), "admin", 1000),
    ("owner", hash_pass("owner123"), "owner", 2000),
    ("paiduser", hash_pass("paid123"), "paid", 200),
    ("freeuser", hash_pass("free123"), "free", 50)
]

for u in users:
    try:
        c.execute("INSERT INTO users (username,password,role,rank) VALUES (?,?,?,?)", u)
    except:
        pass

# ---------------- SAMPLE GAMES ----------------
games = [
    ("Snake", "https://www.crazygames.com/embed/snake", "https://img.crazygames.com/snake.png", "free"),
    ("Subway Surfers", "https://www.crazygames.com/embed/subway-surfers", "https://img.poki.com/subway.png", "free"),
    ("Car Racing EXE", "C:/Games/CarRacing.exe", "https://via.placeholder.com/200", "paid"),
    ("Bubble Shooter APK", "C:/Games/BubbleShooter.apk", "https://via.placeholder.com/200", "paid")
]

for g in games:
    try:
        c.execute("INSERT INTO games (name,path,img,type) VALUES (?,?,?,?)", g)
    except:
        pass

conn.commit()
conn.close()

print("✅ Powerful database created successfully!")