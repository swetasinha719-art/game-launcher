from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sqlite3, hashlib, time, json

app = Flask(__name__)
CORS(app)

DB = 'users.db'
maintenance_mode = False
stats = {
    "uptime": time.time(),
    "total_games": 0,
    "online_users": 0,
    "likes": 0
}

# ------------------- DB -------------------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                role TEXT
                )""")
    c.execute("""CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                game_name TEXT
                )""")
    conn.commit()
    conn.close()

def hash_pass(password):
    return hashlib.sha256(password.encode()).hexdigest()

def seed_users():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    users = [('owner', hash_pass('owner123'), 'owner'),
             ('paiduser', hash_pass('paid123'), 'paid'),
             ('freeuser', hash_pass('free123'), 'free')]
    for u in users:
        try: c.execute("INSERT INTO users (username,password,role) VALUES (?,?,?)", u)
        except: pass
    conn.commit()
    conn.close()

init_db()
seed_users()

# ------------------- Auth -------------------
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username, password = data.get("username"), data.get("password")
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT id, role, password FROM users WHERE username=?", (username,))
    user = c.fetchone()
    conn.close()
    if user and user[2] == hash_pass(password):
        return jsonify({"status":"ok","role":user[1]})
    return jsonify({"status":"error","msg":"Invalid credentials"})

# ------------------- Games -------------------
all_games = [
    {"name":"Snake","url":"https://www.crazygames.com/embed/snake","role":"free"},
    {"name":"Subway Surfers","url":"https://www.crazygames.com/embed/subway-surfers","role":"free"},
    {"name":"Madalin Cars","url":"https://www.crazygames.com/embed/madalin-stunt-cars-2","role":"paid"}
]

@app.route("/games")
def get_games():
    role = request.args.get("role","free")
    filtered = [g for g in all_games if g['role'] in ['free', role]]
    stats["total_games"] = len(filtered)
    return jsonify(filtered)

# ------------------- Favorites -------------------
@app.route("/favorites/<username>", methods=["GET","POST","DELETE"])
def favorites(username):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE username=?", (username,))
    user = c.fetchone()
    if not user: return jsonify([])
    user_id = user[0]
    if request.method=="GET":
        c.execute("SELECT game_name FROM favorites WHERE user_id=?", (user_id,))
        favs = [row[0] for row in c.fetchall()]
        return jsonify(favs)
    elif request.method=="POST":
        game = request.json.get("game")
        c.execute("INSERT INTO favorites (user_id, game_name) VALUES (?,?)",(user_id,game))
    elif request.method=="DELETE":
        game = request.json.get("game")
        c.execute("DELETE FROM favorites WHERE user_id=? AND game_name=?",(user_id,game))
    conn.commit(); conn.close()
    return jsonify({"status":"ok"})

# ------------------- Maintenance -------------------
@app.route("/maintenance", methods=["POST"])
def maintenance():
    global maintenance_mode
    data = request.json
    maintenance_mode = data.get("status", False)
    return jsonify({"status":"ok","maintenance":maintenance_mode})

# ------------------- Stats -------------------
@app.route("/stats")
def get_stats():
    stats["online_users"] = 5  # demo
    stats["uptime_hours"] = int((time.time()-stats["uptime"])/3600)
    return jsonify(stats)

# ------------------- Admin Only -------------------
@app.route("/admin")
def admin_panel():
    auth = request.args.get("auth")
    if auth != "owner_token":  # replace with proper owner token
        return "Access Denied",403
    return send_from_directory("static","admin.html")

# ------------------- Chat -------------------
chat_messages = []
@app.route("/chat", methods=["GET","POST"])
def chat():
    if request.method=="GET":
        return jsonify(chat_messages)
    else:
        msg = request.json
        chat_messages.append(msg)
        if len(chat_messages)>50: chat_messages.pop(0)
        return jsonify({"status":"ok"})

# ------------------- Run -------------------
if __name__=="__main__":
    app.run(debug=True)