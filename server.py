from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, json, os, jwt, hmac, hashlib, logging, re, uuid, traceback, razorpay
from datetime import datetime, timedelta, timezone
from typing import Callable, Any, TypeVar, cast
from functools import wraps

T = TypeVar('T', bound=Callable[..., Any])

# Fixed: Configure logging FIRST before any logger calls
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Fixed: Define all configuration BEFORE app creation
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY or SECRET_KEY == "your-secret-key-change-in-production":
    if os.getenv("ENVIRONMENT") == "production":
        raise ValueError("JWT_SECRET_KEY environment variable must be set for production")
    SECRET_KEY = "dev-key-change-in-production"

# Ensure SECRET_KEY is always a string for jwt.encode()/jwt.decode()
SECRET_KEY = cast(str, SECRET_KEY)

REFRESH_SECRET_KEY = os.getenv("JWT_REFRESH_SECRET_KEY", SECRET_KEY + "_refresh")
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "rzp_test_placeholder")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "test_key")
TOKEN_EXPIRY = int(os.getenv("TOKEN_EXPIRY_HOURS", "24"))
REFRESH_TOKEN_EXPIRY = int(os.getenv("REFRESH_TOKEN_EXPIRY_DAYS", "30"))

DB = os.getenv("DATABASE_PATH", "launcher.db")
LATEST_VERSION = "2.0.0"
UPDATE_TIME = "18:00"

try:
    RAZORPAY_CLIENT = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
except Exception as razorpay_error:
    RAZORPAY_CLIENT = None
    logger = logging.getLogger(__name__)
    logger.warning(f"Razorpay client initialization failed: {razorpay_error}")

# Fixed: Initialize Flask app
app = Flask(__name__, static_folder="static")
app.config['JSON_SORT_KEYS'] = False
app.config['SECRET_KEY'] = SECRET_KEY

# Fixed: Enable CORS AFTER app creation
CORS(app, resources={r"/*": {"origins": os.getenv("ALLOWED_ORIGINS", "*")}})

# Fixed: Initialize SocketIO AFTER app and CORS configuration
socketio = SocketIO(app, cors_allowed_origins=os.getenv("ALLOWED_ORIGINS", "*"))

logger.info("✓ Flask app and SocketIO initialized successfully")


def db():
    """Get database connection with thread safety and WAL mode"""
    conn = sqlite3.connect(DB, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # Write-Ahead Logging for concurrency
    return conn


def migrate_users_schema(conn: sqlite3.Connection) -> list[str]:
    """
    Migrate users table schema by adding missing columns.
    Preserves existing data and logs all migrations.
    """
    c = conn.cursor()
    
    # Get current table structure
    c.execute("PRAGMA table_info(users)")
    existing_columns = {row[1] for row in c.fetchall()}
    
    migrations_applied: list[str] = []
    
    # Define required columns with their SQL definitions
    required_columns = {
        'email': 'TEXT',
        'is_active': 'INTEGER DEFAULT 1',
        'refresh_token': 'TEXT',
        'created_at': 'TEXT',
        'updated_at': 'TEXT'
    }
    
    # Check and add missing columns
    for column_name, column_def in required_columns.items():
        if column_name not in existing_columns:
            try:
                alter_query = f"ALTER TABLE users ADD COLUMN {column_name} {column_def}"
                c.execute(alter_query)
                migrations_applied.append(column_name)
                logger.info(f"✓ Migrated: Added column 'users.{column_name}' ({column_def})")
            except sqlite3.OperationalError as e:
                logger.error(f"✗ Migration failed for column '{column_name}': {e}")
    
    conn.commit()
    
    if migrations_applied:
        logger.info(f"✓ Schema migration completed. Columns added: {', '.join(migrations_applied)}")
    else:
        logger.info("✓ Users table schema is up-to-date. No migrations needed.")
    
    return migrations_applied


def init_db():
    """
    Fixed: Initialize database schema. Creates tables if they don't exist.
    Includes automatic schema migrations for backward compatibility.
    """
    try:
        conn = db()
        c = conn.cursor()

        # Users table with role-based access control
        c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'free' CHECK (role IN ('free', 'paid', 'ultra', 'admin', 'owner')),
            favorites TEXT DEFAULT '[]',
            recent TEXT DEFAULT '[]',
            settings TEXT DEFAULT '{}',
            theme TEXT DEFAULT 'dark',
            launch_count INTEGER DEFAULT 0,
            last_login TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            refresh_token TEXT,
            refresh_token_expiry TEXT,
            is_active INTEGER DEFAULT 1,
            email_verified INTEGER DEFAULT 0
        )
        """)
        
        # Run schema migrations for backward compatibility
        migrate_users_schema(conn)

        # Payments table for subscription tracking
        c.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            payment_id TEXT UNIQUE NOT NULL,
            order_id TEXT,
            amount INTEGER NOT NULL,
            currency TEXT DEFAULT 'INR',
            new_role TEXT CHECK (new_role IN ('free', 'paid', 'ultra', 'admin', 'owner')),
            status TEXT DEFAULT 'completed',
            payment_method TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (username) REFERENCES users(username)
        )
        """)

        # Lobbies table for multiplayer games
        c.execute("""
        CREATE TABLE IF NOT EXISTS lobbies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_code TEXT UNIQUE NOT NULL,
            host TEXT NOT NULL,
            players TEXT DEFAULT '[]',
            max_players INTEGER DEFAULT 4,
            game_mode TEXT DEFAULT 'casual',
            is_private INTEGER DEFAULT 0,
            password TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_activity TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (host) REFERENCES users(username)
        )
        """)

        # Store table for game catalog
        c.execute("""
        CREATE TABLE IF NOT EXISTS store (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            image TEXT,
            price INTEGER DEFAULT 0,
            category TEXT DEFAULT 'game',
            download_url TEXT,
            file_size INTEGER,
            version TEXT,
            is_featured INTEGER DEFAULT 0,
            is_available INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Versions table for OTA updates
        c.execute("""
        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version TEXT UNIQUE NOT NULL,
            download_url TEXT NOT NULL,
            checksum TEXT NOT NULL,
            release_date TEXT DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1,
            is_rollback_eligible INTEGER DEFAULT 1,
            file_size INTEGER NOT NULL,
            changelog TEXT,
            min_version_required TEXT,
            force_update INTEGER DEFAULT 0
        )
        """)

        # Purchase history table
        c.execute("""
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            item_type TEXT DEFAULT 'game',
            purchase_date TEXT DEFAULT CURRENT_TIMESTAMP,
            download_count INTEGER DEFAULT 0,
            last_download TEXT,
            FOREIGN KEY (username) REFERENCES users(username),
            FOREIGN KEY (item_id) REFERENCES store(id)
        )
        """)

        # Create performance indexes - Fixed: Safe index creation with error handling
        try:
            c.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)")
            # Note: Wrap potentially problematic indexes in try-except
            try:
                c.execute("CREATE INDEX IF NOT EXISTS idx_users_last_login ON users(last_login)")
            except sqlite3.OperationalError:
                logger.warning("Could not create index on last_login - column may not exist in older schema")
            
            c.execute("CREATE INDEX IF NOT EXISTS idx_payments_username ON payments(username)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_payments_created_at ON payments(created_at)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_lobbies_room_code ON lobbies(room_code)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_lobbies_host ON lobbies(host)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_versions_is_active ON versions(is_active)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_store_category ON store(category)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_purchases_username ON purchases(username)")
        except sqlite3.OperationalError as e:
            logger.warning(f"Index creation warning (may be ok for existing databases): {e}")

        conn.commit()
        conn.close()
        logger.info("✓ Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization error: {e}\n{traceback.format_exc()}")
        # Don't raise - allow app to continue with existing DB
        logger.info("! Continuing with existing database schema...")


init_db()


# -------------------------
# JWT TOKEN FUNCTIONS WITH REFRESH TOKENS
# -------------------------
def generate_access_token(username: str, role: str = 'free') -> str:
    """Generate JWT access token with role"""
    payload = {
        'username': username,
        'role': role,
        'exp': datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRY),
        'iat': datetime.now(timezone.utc),
        'type': 'access'
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def generate_refresh_token(username: str) -> str:
    """Generate JWT refresh token"""
    payload = {
        'username': username,
        'exp': datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRY),
        'iat': datetime.now(timezone.utc),
        'type': 'refresh'
    }
    return jwt.encode(payload, REFRESH_SECRET_KEY, algorithm='HS256')

def verify_token(token: str, token_type: str = 'access') -> dict[str, Any] | None:
    """Verify and decode JWT token"""
    try:
        secret = SECRET_KEY if token_type == 'access' else REFRESH_SECRET_KEY
        payload = jwt.decode(token, secret, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def store_refresh_token(username: str, refresh_token: str) -> None:
    """Store refresh token in database"""
    conn = db()
    c = conn.cursor()
    expiry = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRY)
    c.execute("""
        UPDATE users
        SET refresh_token = ?, refresh_token_expiry = ?
        WHERE username = ?
    """, (refresh_token, expiry.isoformat(), username))
    conn.commit()
    conn.close()

def invalidate_refresh_token(username: str) -> None:
    """Invalidate refresh token"""
    conn = db()
    c = conn.cursor()
    c.execute("""
        UPDATE users
        SET refresh_token = NULL, refresh_token_expiry = NULL
        WHERE username = ?
    """, (username,))
    conn.commit()
    conn.close()

def get_user_by_refresh_token(refresh_token: str) -> str | None:
    """Get user by refresh token"""
    conn = db()
    c = conn.cursor()
    c.execute("""
        SELECT username, refresh_token_expiry
        FROM users
        WHERE refresh_token = ? AND is_active = 1
    """, (refresh_token,))
    result = c.fetchone()
    conn.close()

    if result:
        username, expiry_str = result
        if expiry_str:
            expiry = datetime.fromisoformat(expiry_str)
            if datetime.now(timezone.utc) < expiry:
                return username
    return None


def require_auth(f: T) -> T:
    """Decorator to protect routes with JWT verification"""
    @wraps(f)
    def decorated_function(*args: Any, **kwargs: Any) -> Any:
        token = None

        # Check for token in Authorization header
        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            try:
                token = auth_header.split(" ")[1]
            except IndexError:
                return jsonify(success=False, message="Invalid authorization header"), 401

        if not token:
            return jsonify(success=False, message="Missing authentication token"), 401

        payload = verify_token(token, 'access')
        if not payload or payload.get('type') != 'access':
            return jsonify(success=False, message="Invalid or expired token"), 401

        # Store username and role in request context for route handler
        request.username = payload['username']
        request.user_role = payload.get('role', 'free')
        return f(*args, **kwargs)
    return cast(T, decorated_function)


def require_role(required_roles: list[str]) -> Callable[[T], T]:
    """Decorator to require specific roles."""
    # Treat owner as an elevated role wherever admin access is required
    if 'admin' in required_roles and 'owner' not in required_roles:
        required_roles = required_roles + ['owner']

    def decorator(f: T) -> T:
        @wraps(f)
        def decorated_function(*args: Any, **kwargs: Any) -> Any:
            token = None

            # Check for token in Authorization header
            if "Authorization" in request.headers:
                auth_header = request.headers["Authorization"]
                try:
                    token = auth_header.split(" ")[1]
                except IndexError:
                    return jsonify(success=False, message="Invalid authorization header"), 401

            if not token:
                return jsonify(success=False, message="Missing authentication token"), 401

            # Verify token
            payload = verify_token(token, 'access')
            if not payload or payload.get('type') != 'access':
                return jsonify(success=False, message="Invalid or expired token"), 401

            # Check role
            user_role = payload.get('role', 'free')
            if user_role not in required_roles:
                return jsonify(success=False, message="Insufficient permissions"), 403

            # Store user info in request context
            request.username = payload['username']
            request.user_role = user_role
            return f(*args, **kwargs)
        return cast(T, decorated_function)
    return decorator


# -------------------------
# WEBSOCKET EVENT HANDLERS FOR REAL-TIME LOBBY UPDATES
# -------------------------
@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logger.info(f"Client connected: {request.sid}")
    emit('connected', {'status': 'success'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    logger.info(f"Client disconnected: {request.sid}")

@socketio.on('join_lobby')
def handle_join_lobby(data: dict[str, Any]) -> None:
    """Handle joining a lobby room"""
    try:
        room_code = data.get('room_code')
        username = data.get('username')

        if not room_code or not username:
            emit('error', {'message': 'Room code and username required'})
            return

        # Verify user is in the lobby
        conn = db()
        lobby = conn.execute("""
            SELECT players, max_players
            FROM lobbies
            WHERE room_code = ? AND host = ?
        """, (room_code, username)).fetchone()

        if not lobby:
            emit('error', {'message': 'Lobby not found or access denied'})
            conn.close()
            return

        players = json.loads(lobby['players'] or '[]')
        if len(players) >= lobby['max_players']:
            emit('error', {'message': 'Lobby is full'})
            conn.close()
            return

        # Join the room
        join_room(room_code)
        emit('lobby_joined', {
            'room_code': room_code,
            'players': players,
            'max_players': lobby['max_players']
        }, room=room_code)

        # Notify others in the room
        emit('player_joined', {
            'username': username,
            'player_count': len(players) + 1
        }, room=room_code, skip_sid=request.sid)

        conn.close()

    except Exception as e:
        logger.error(f"Error joining lobby: {e}")
        emit('error', {'message': 'Failed to join lobby'})

@socketio.on('leave_lobby')
def handle_leave_lobby(data: dict[str, Any]) -> None:
    """Handle leaving a lobby room"""
    try:
        room_code = data.get('room_code')
        username = data.get('username')

        if room_code:
            leave_room(room_code)
            emit('lobby_left', {'room_code': room_code})

            # Notify others in the room
            emit('player_left', {'username': username}, room=room_code)

    except Exception as e:
        logger.error(f"Error leaving lobby: {e}")

@socketio.on('lobby_message')
def handle_lobby_message(data: dict[str, Any]) -> None:
    """Handle chat messages in lobby"""
    try:
        room_code = data.get('room_code')
        username = data.get('username')
        message = data.get('message')

        if not all([room_code, username, message]):
            return

        # Sanitize message
        message = cast(str, message)
        if len(message) > 500:
            message = message[:500] + "..."

        message_data = {
            'username': username,
            'message': message,
            'timestamp': datetime.now().isoformat()
        }

        # Broadcast to room
        emit('chat_message', message_data, room=room_code)

    except Exception as e:
        logger.error(f"Error handling lobby message: {e}")

@socketio.on('lobby_update')
def handle_lobby_update(data: dict[str, Any]) -> None:
    """Handle lobby state updates"""
    try:
        room_code = data.get('room_code')
        update_type = data.get('type')
        update_data = data.get('data', {})

        if not room_code or not update_type:
            return

        # Broadcast update to room
        emit('lobby_updated', {
            'type': update_type,
            'data': update_data,
            'timestamp': datetime.now().isoformat()
        }, room=room_code)

    except Exception as e:
        logger.error(f"Error handling lobby update: {e}")


# -------------------------
# STATIC FILE ROUTES
# -------------------------
@app.route("/")
def home():
    """Serve login page"""
    return send_from_directory("static", "login.html")


@app.route("/dashboard")
def dashboard():
    return send_from_directory("static", "index.html")


@app.route("/admin.html")
@app.route("/Stats_Panel.html")
@require_role(['admin'])
def protected_admin_pages():
    filename = request.path.lstrip('/')
    return send_from_directory("static", filename)


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory("static", filename)


# -------------------------
# AUTH WITH ENHANCED SECURITY
# -------------------------
def validate_password(password: str) -> tuple[bool, str]:
    """Validate password strength"""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    return True, "Valid password"

def validate_email(email: str) -> bool:
    """Validate email format"""
    if not email or not isinstance(email, str):
        return False
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

@app.route("/signup", methods=["POST"])
def signup():
    data = request.json

    if not data or not data.get("username") or not data.get("password"):
        return jsonify(success=False, message="Username and password required"), 400

    username = data["username"].strip()
    password = data["password"]
    email = data.get("email", "").strip()

    # Validate username
    if len(username) < 3 or len(username) > 50:
        return jsonify(success=False, message="Username must be 3-50 characters"), 400
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return jsonify(success=False, message="Username can only contain letters, numbers, underscores, and hyphens"), 400

    # Validate password
    valid, msg = validate_password(password)
    if not valid:
        return jsonify(success=False, message=msg), 400

    # Validate email if provided
    if email and not validate_email(email):
        return jsonify(success=False, message="Invalid email format"), 400

    conn = db()
    try:
        conn.execute("""
            INSERT INTO users (username, password, email, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            username,
            generate_password_hash(password),
            email if email else None,
            datetime.now().isoformat()
        ))
        conn.commit()

        # Generate tokens for immediate login
        access_token = generate_access_token(username, 'free')
        refresh_token = generate_refresh_token(username)
        store_refresh_token(username, refresh_token)

        return jsonify(
            success=True,
            access_token=access_token,
            refresh_token=refresh_token,
            username=username,
            role="free",
            email=email,
            launch_count=0,
            message="Account created successfully"
        )

    except sqlite3.IntegrityError as e:
        if "username" in str(e):
            return jsonify(success=False, message="Username already exists"), 409
        elif "email" in str(e):
            return jsonify(success=False, message="Email already registered"), 409
        else:
            return jsonify(success=False, message="Registration failed"), 500
    finally:
        conn.close()


@app.route("/login", methods=["POST"])
def login():
    data = request.json
    if not data or not data.get("username") or not data.get("password"):
        return jsonify(success=False, message="Username and password required"), 400

    conn = db()
    row = conn.execute(
        "SELECT password, role, is_active, email, launch_count FROM users WHERE username=?",
        (data["username"],)
    ).fetchone()

    if row and check_password_hash(row["password"], data["password"]) and row["is_active"]:
        # Update last login
        conn.execute(
            "UPDATE users SET last_login=? WHERE username=?",
            (datetime.now().isoformat(), data["username"])
        )

        # Generate tokens
        access_token = generate_access_token(data["username"], row["role"])
        refresh_token = generate_refresh_token(data["username"])

        # Store refresh token
        store_refresh_token(data["username"], refresh_token)

        conn.commit()
        conn.close()

        return jsonify(
            success=True,
            access_token=access_token,
            refresh_token=refresh_token,
            username=data["username"],
            role=row["role"],
            email=row["email"],
            launch_count=row["launch_count"]
        )

    conn.close()
    return jsonify(success=False, message="Invalid login credentials"), 401


@app.route("/refresh", methods=["POST"])
def refresh_token():
    """Refresh access token using refresh token"""
    data = request.json
    refresh_token = data.get("refresh_token")

    if not refresh_token:
        return jsonify(success=False, message="Refresh token required"), 400

    # Verify refresh token
    payload = verify_token(refresh_token, 'refresh')
    if not payload or payload.get('type') != 'refresh':
        return jsonify(success=False, message="Invalid refresh token"), 401

    username = payload['username']

    # Check if refresh token is still valid in database
    stored_username = get_user_by_refresh_token(refresh_token)
    if not stored_username or stored_username != username:
        return jsonify(success=False, message="Refresh token expired or invalid"), 401

    # Get user role
    conn = db()
    row = conn.execute("SELECT role FROM users WHERE username=?", (username,)).fetchone()
    conn.close()

    if not row:
        return jsonify(success=False, message="User not found"), 404

    # Generate new access token
    new_access_token = generate_access_token(username, row['role'])

    return jsonify(
        success=True,
        access_token=new_access_token,
        username=username,
        role=row['role']
    )


@app.route("/logout", methods=["POST"])
@require_auth
def logout():
    """Logout user by invalidating refresh token"""
    username = request.username

    # Invalidate refresh token
    invalidate_refresh_token(username)

    return jsonify(success=True, message="Logged out successfully")


# -------------------------
# CLOUD SYNC
# -------------------------
@app.route("/sync/save", methods=["POST"])
@require_auth
def sync_save():
    data = request.json
    conn = db()
    conn.execute(
        "UPDATE users SET favorites=?, recent=? WHERE username=?",
        (
            json.dumps(data.get("favorites", [])),
            json.dumps(data.get("recent", [])),
            request.username
        )
    )
    conn.commit()
    conn.close()
    return jsonify(success=True)


@app.route("/profile")
@require_auth
def get_profile():
    """Get user profile information"""
    try:
        conn = db()
        row = conn.execute("""
            SELECT username, email, role, favorites, recent, theme, launch_count, created_at, last_login
            FROM users WHERE username=?
        """, (request.username,)).fetchone()
        conn.close()

        if not row:
            return jsonify(success=False, message="User not found"), 404

        return jsonify({
            'success': True,
            'profile': {
                'username': row['username'],
                'email': row['email'],
                'role': row['role'],
                'favorites': json.loads(row['favorites'] or '[]'),
                'recent': json.loads(row['recent'] or '[]'),
                'theme': row['theme'],
                'launch_count': row['launch_count'],
                'created_at': row['created_at'],
                'last_login': row['last_login']
            }
        })
    except Exception as e:
        logger.error(f"Error getting profile: {e}")
        return jsonify(success=False, message="Failed to load profile"), 500


# -------------------------
# GAME LAUNCH TRACKER
# -------------------------
@app.route("/launch", methods=["POST"])
@require_auth
def launch():
    data = request.json
    conn = db()
    row = conn.execute(
        "SELECT recent, launch_count FROM users WHERE username=?",
        (request.username,)
    ).fetchone()

    recent = json.loads(row["recent"] or "[]")
    game = data["game"]

    if game in recent:
        recent.remove(game)
    recent.insert(0, game)
    recent = recent[:5]

    conn.execute(
        "UPDATE users SET recent=?, launch_count=? WHERE username=?",
        (json.dumps(recent), row["launch_count"] + 1, request.username)
    )
    conn.commit()
    conn.close()
    return jsonify(success=True)


# -------------------------
# OTA UPDATE + PATCH NOTES
# -------------------------
def sign_update_url(version_str, url, checksum):
    """Generate HMAC signature for OTA update URL"""
    message = f"{version_str}|{url}|{checksum}"
    signature = hmac.new(
        SECRET_KEY.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return signature


def verify_update_signature(version_str, url, checksum, signature):
    """Verify OTA update URL signature"""
    expected_sig = sign_update_url(version_str, url, checksum)
    return hmac.compare_digest(expected_sig, signature)


@app.route("/version/check")
def check_update():
    """Check for available updates"""
    try:
        conn = db()
        version_row = conn.execute(
            "SELECT version, download_url, checksum, file_size, changelog, force_update FROM versions WHERE is_active=1 ORDER BY release_date DESC LIMIT 1"
        ).fetchone()
        conn.close()

        if not version_row:
            return jsonify({
                'update_available': False,
                'current_version': LATEST_VERSION,
                'message': 'No updates available'
            })

        # Compare versions (simple string comparison for now)
        current_version = LATEST_VERSION
        latest_version = version_row['version']

        update_available = latest_version != current_version

        return jsonify({
            'update_available': update_available,
            'current_version': current_version,
            'latest_version': latest_version,
            'download_url': version_row['download_url'],
            'checksum': version_row['checksum'],
            'file_size': version_row['file_size'],
            'changelog': version_row['changelog'],
            'force_update': bool(version_row['force_update'])
        })
    except Exception as e:
        logger.error(f"Error checking for updates: {e}")
        return jsonify({
            'update_available': False,
            'error': 'Failed to check for updates'
        }), 500


@app.route("/patch-notes")
def patch_notes():
    return jsonify(notes=[
        "AAA splash screen added",
        "Auto updater enabled",
        "Cloud sync upgraded",
        "Premium store enabled"
    ])


@app.route("/next-update")
def next_update():
    now = datetime.now()
    hh, mm = map(int, UPDATE_TIME.split(":"))
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return jsonify(next_update=target.isoformat(), display=target.strftime("%H:%M"))


@app.route("/version/history")
def version_history():
    """Get version history with rollback eligibility"""
    conn = db()
    rows = conn.execute(
        "SELECT version, release_date, is_active, is_rollback_eligible FROM versions ORDER BY release_date DESC LIMIT 20"
    ).fetchall()
    conn.close()
    
    history = [
        {
            "version": r["version"],
            "release_date": r["release_date"],
            "is_active": bool(r["is_active"]),
            "can_rollback": bool(r["is_rollback_eligible"])
        }
        for r in rows
    ]
    return jsonify(success=True, history=history)


@app.route("/version/rollback", methods=["POST"])
def rollback_version():
    """Rollback to a previous version"""
    data = request.json
    target_version = data.get("version")
    
    if not target_version:
        return jsonify(success=False, message="Version not specified"), 400
    
    conn = db()
    
    # Check if target version exists and is rollback eligible
    target = conn.execute(
        "SELECT download_url, checksum, file_size FROM versions WHERE version=? AND is_rollback_eligible=1",
        (target_version,)
    ).fetchone()
    
    if not target:
        conn.close()
        return jsonify(success=False, message="Version not found or not rollback eligible"), 404
    
    # Disable current active version
    conn.execute("UPDATE versions SET is_active=0 WHERE is_active=1")
    
    # Activate target version
    conn.execute("UPDATE versions SET is_active=1 WHERE version=?", (target_version,))
    
    conn.commit()
    conn.close()
    
    signature = sign_update_url(target_version, target["download_url"], target["checksum"])
    
    return jsonify(
        success=True,
        version=target_version,
        download=target["download_url"],
        checksum=target["checksum"],
        file_size=target["file_size"],
        signature=signature
    )


@app.route("/version/register", methods=["POST"])
def register_version():
    """Register a new version (admin only - should add admin check)"""
    data = request.get_json(silent=True) or {}

    if not data:
        return jsonify(success=False, message="Invalid or missing JSON payload"), 400

    required = ["version", "download_url", "checksum", "file_size"]
    missing_fields = [k for k in required if k not in data]
    if missing_fields:
        return jsonify(success=False, message=f"Missing fields: {', '.join(missing_fields)}"), 400

    conn = db()

    try:
        conn.execute(
            "INSERT INTO versions (version, download_url, checksum, release_date, is_active, is_rollback_eligible, file_size) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                data["version"],
                data["download_url"],
                data["checksum"],
                datetime.now().isoformat(),
                data.get("is_active", 1),
                data.get("is_rollback_eligible", 1),
                data["file_size"]
            )
        )
        conn.commit()
        conn.close()
        return jsonify(success=True, version=data["version"])
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify(success=False, message="Version already exists"), 400


@app.route("/version.json")
def serve_version_json():
    """Serve version information for auto updater"""
    try:
        version_file = os.path.join(os.getcwd(), "version.json")
        if os.path.exists(version_file):
            return send_from_directory(
                os.getcwd(),
                "version.json",
                as_attachment=False
            )
        else:
            # Fallback to database version info
            conn = db()
            version_row = conn.execute(
                "SELECT version, download_url, checksum, file_size, changelog, force_update FROM versions WHERE is_active=1 ORDER BY release_date DESC LIMIT 1"
            ).fetchone()
            conn.close()

            if version_row:
                version_data = {
                    "version": version_row["version"],
                    "download_url": version_row["download_url"],
                    "checksum": version_row["checksum"],
                    "file_size": version_row["file_size"],
                    "changelog": version_row["changelog"],
                    "force_update": bool(version_row["force_update"]),
                    "min_version_required": "2.0.0"
                }
                return jsonify(version_data)
            else:
                return jsonify({"error": "No version information available"}), 404
    except Exception as e:
        logger.error(f"Error serving version.json: {e}")
        return jsonify({"error": "Failed to serve version information"}), 500


@app.route("/updates/<path:filename>")
def serve_update_files(filename):
    """Serve update files (zip, exe, etc.)"""
    try:
        updates_dir = os.path.join(os.getcwd(), "updates")
        if not os.path.exists(updates_dir):
            os.makedirs(updates_dir)

        file_path = os.path.join(updates_dir, filename)

        if not os.path.exists(file_path):
            return jsonify(success=False, message=f"Update file {filename} not found"), 404

        return send_from_directory(
            updates_dir,
            filename,
            as_attachment=True
        )
    except Exception as e:
        logger.error(f"Error serving update file {filename}: {e}")
        return jsonify(success=False, message="Failed to serve update file"), 500


@app.route("/GameLauncherPro_Update.exe")
def serve_update():
    """Legacy route - serve the update executable file"""
    update_path = os.path.join(os.getcwd(), "build", "GameLauncherPro", "GameLauncherPro.exe")

    # Check if the update file exists
    if not os.path.exists(update_path):
        # Try alternative locations
        alt_paths = [
            os.path.join(os.getcwd(), "GameLauncherPro.exe"),
            os.path.join(os.getcwd(), "dist", "GameLauncherPro.exe"),
            os.path.join(os.getcwd(), "GameLauncherPro_Update.exe")
        ]

        for path in alt_paths:
            if os.path.exists(path):
                update_path = path
                break
        else:
            return jsonify(success=False, message="Update file not found"), 404

    try:
        return send_from_directory(
            os.path.dirname(update_path),
            os.path.basename(update_path),
            as_attachment=True,
            download_name="GameLauncherPro_Update.exe"
        )
    except Exception as e:
        logger.error(f"Error serving update file: {e}")
        return jsonify(success=False, message="Failed to serve update file"), 500


# -------------------------
# PAYMENT + STORE
# -------------------------
def verify_razorpay_signature(order_id, payment_id, signature):
    """Verify Razorpay payment signature"""
    if RAZORPAY_CLIENT:
        try:
            RAZORPAY_CLIENT.utility.verify_payment_signature({
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature
            })
            return True
        except Exception as razorpay_error:
            logger.warning(f"Razorpay signature verification failed: {razorpay_error}")
            return False

    message = f"{order_id}|{payment_id}"
    expected_signature = hmac.new(
        RAZORPAY_KEY_SECRET.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected_signature, signature)


def fetch_razorpay_order(order_id: str) -> dict[str, Any] | None:
    """Fetch Razorpay order details for server-side validation."""
    if not RAZORPAY_CLIENT:
        return None
    try:
        return RAZORPAY_CLIENT.order.fetch(order_id)
    except Exception as razorpay_error:
        logger.warning(f"Failed to fetch Razorpay order {order_id}: {razorpay_error}")
        return None


@app.route('/create-order', methods=['POST'])
@app.route('/payment/order', methods=['POST'])
@require_auth
def create_payment_order():
    data = request.json or {}
    amount = int(data.get('amount', 0))
    currency = data.get('currency', 'INR')
    new_role = data.get('new_role', 'paid')

    if amount <= 0:
        return jsonify(success=False, message='Invalid order amount'), 400
    if not RAZORPAY_CLIENT:
        return jsonify(success=False, message='Razorpay is not configured'), 500

    receipt = f"receipt_{uuid.uuid4().hex[:12]}"
    order_data = {
        'amount': amount,
        'currency': currency,
        'receipt': receipt,
        'payment_capture': 1
    }

    try:
        order = RAZORPAY_CLIENT.order.create(order_data)
    except Exception as order_error:
        logger.error(f"Failed to create Razorpay order: {order_error}")
        return jsonify(success=False, message='Failed to create payment order'), 500

    return jsonify(success=True, order=order, key=RAZORPAY_KEY_ID, new_role=new_role)


@app.route('/verify-payment', methods=['POST'])
@app.route("/payment/verify", methods=["POST"])
@require_auth
def verify_payment():
    data = request.json or {}

    order_id = data.get("order_id")
    payment_id = data.get("payment_id")
    signature = data.get("signature")
    new_role = data.get("new_role", "paid")
    amount = int(data.get("amount", 0))
    currency = data.get("currency", "INR")
    payment_method = data.get("payment_method", "")

    if not all([order_id, payment_id, signature]):
        return jsonify(success=False, message="Missing payment details"), 400

    order_details = fetch_razorpay_order(order_id)
    if order_details:
        expected_amount = int(order_details.get('amount', 0))
        if amount and expected_amount != amount:
            return jsonify(success=False, message="Order amount mismatch"), 400
        currency = order_details.get('currency', currency)

    if not verify_razorpay_signature(order_id, payment_id, signature):
        return jsonify(success=False, message="Invalid payment signature"), 403

    conn = db()
    existing = conn.execute(
        "SELECT id FROM payments WHERE payment_id=?",
        (payment_id,)
    ).fetchone()

    if existing:
        conn.close()
        return jsonify(success=False, message="Payment already processed"), 400

    conn.execute("UPDATE users SET role=? WHERE username=?", (new_role, request.username))
    conn.execute(
        "INSERT INTO payments (username, payment_id, order_id, amount, currency, new_role, payment_method, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            request.username,
            payment_id,
            order_id,
            amount,
            currency,
            new_role,
            payment_method,
            datetime.now().isoformat()
        )
    )
    conn.commit()
    conn.close()
    return jsonify(success=True, new_role=new_role)


@app.route("/payment/history")
@require_auth
def payment_history():
    conn = db()
    rows = conn.execute(
        "SELECT id, payment_id, amount, new_role, created_at FROM payments WHERE username=? ORDER BY created_at DESC",
        (request.username,)
    ).fetchall()
    conn.close()
    
    history = [
        {
            "id": r["id"],
            "payment_id": r["payment_id"],
            "amount": r["amount"],
            "role": r["new_role"],
            "date": r["created_at"]
        }
        for r in rows
    ]
    return jsonify(success=True, payments=history)


@app.route("/store")
def store():
    conn = db()
    rows = conn.execute("SELECT * FROM store").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# -------------------------
# MULTIPLAYER LOBBY
# -------------------------
@app.route("/lobby/create", methods=["POST"])
@require_auth
def create_lobby():
    data = request.json
    # Verify user is creating lobby for themselves
    if request.username != data.get("host"):
        return jsonify(success=False, message="Unauthorized"), 403
    
    conn = db()
    conn.execute(
        "INSERT INTO lobbies (room_code, host, players) VALUES (?, ?, ?)",
        (data["room_code"], request.username, json.dumps([request.username]))
    )
    conn.commit()
    conn.close()
    return jsonify(success=True)


@app.route("/lobby/join", methods=["POST"])
@require_auth
def join_lobby():
    data = request.json
    room_code = data.get("room_code")
    
    conn = db()
    lobby = conn.execute(
        "SELECT players FROM lobbies WHERE room_code=?",
        (room_code,)
    ).fetchone()
    
    if not lobby:
        conn.close()
        return jsonify(success=False, message="Lobby not found"), 404
    
    players = json.loads(lobby["players"])
    
    # Check if player already in lobby
    if request.username in players:
        conn.close()
        return jsonify(success=False, message="Already in lobby"), 400
    
    # Check max 4 players
    if len(players) >= 4:
        conn.close()
        return jsonify(success=False, message="Lobby is full"), 400
    
    players.append(request.username)
    conn.execute(
        "UPDATE lobbies SET players=? WHERE room_code=?",
        (json.dumps(players), room_code)
    )
    conn.commit()
    conn.close()
    return jsonify(success=True, players=players)


@app.route("/lobby/list")
@require_auth
def list_lobbies():
    """List all active lobbies for the user"""
    try:
        conn = db()
        # Get all public lobbies and private lobbies where user is the host
        lobbies = conn.execute("""
            SELECT id, room_code, host, players, max_players, game_mode, is_private
            FROM lobbies
            WHERE is_private = 0 OR host = ?
            ORDER BY created_at DESC
        """, (request.username,)).fetchall()

        lobby_list = []
        for lobby in lobbies:
            players = json.loads(lobby['players'] or '[]')
            lobby_list.append({
                'id': lobby['id'],
                'room_code': lobby['room_code'],
                'host': lobby['host'],
                'players': players,
                'max_players': lobby['max_players'],
                'game_mode': lobby['game_mode'],
                'is_private': bool(lobby['is_private']),
                'player_count': len(players)
            })

        conn.close()
        return jsonify({'success': True, 'lobbies': lobby_list})
    except Exception as e:
        logger.error(f"Error listing lobbies: {e}")
        return jsonify({'success': False, 'message': 'Failed to load lobbies'}), 500


# -------------------------
# ADMIN ANALYTICS (REQUIRES ADMIN ROLE)
# -------------------------
@app.route("/admin/verify")
@require_role(['admin'])
def admin_verify():
    """Fixed: Verify admin access - endpoint required by admin.html"""
    return jsonify(success=True, message="Admin verified", role=request.user_role)


@app.route("/admin/stats")
@require_role(['admin'])
def stats():
    """Fixed: Get dashboard statistics for admin panel"""
    try:
        conn = db()
        users = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()[0]
        paid = conn.execute("SELECT COUNT(*) as c FROM users WHERE role!='free'").fetchone()[0]
        launches = conn.execute("SELECT COALESCE(SUM(launch_count),0) as c FROM users").fetchone()[0]

        # Daily active users (logged in today)
        today = datetime.now().date().isoformat()
        daily_active = conn.execute(
            "SELECT COUNT(*) as c FROM users WHERE last_login LIKE ?",
            (f"{today}%",)
        ).fetchone()[0]

        # Total revenue
        total_revenue = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as c FROM payments"
        ).fetchone()[0]

        conn.close()
        return jsonify(
            total_users=users,
            paid_users=paid,
            total_launches=launches,
            daily_active_users=daily_active,
            total_revenue=total_revenue,
            online_users=users,
            active_games=10
        )
    except Exception as e:
        logger.error(f"Admin stats error: {e}")
        return jsonify(success=False, message="Stats fetch failed"), 500


@app.route("/admin/users")
@require_role(['admin'])
def admin_users():
    """Fixed: Get all users for admin panel - required by admin.html"""
    try:
        conn = db()
        rows = conn.execute(
            "SELECT username, email, role, launch_count, created_at FROM users ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
        conn.close()
        
        users = [
            {
                "username": r["username"],
                "email": r["email"],
                "role": r["role"],
                "games_played": r["launch_count"],
                "created_at": r["created_at"]
            }
            for r in rows
        ]
        return jsonify(users)
    except Exception as e:
        logger.error(f"Admin users error: {e}")
        return jsonify(success=False, message="Users fetch failed"), 500


@app.route("/admin/payments")
@require_role(['admin'])
def admin_payments():
    """Fixed: Get all payments for admin panel - required by admin.html"""
    try:
        conn = db()
        rows = conn.execute(
            "SELECT id, payment_id, username, amount, new_role as status, created_at FROM payments ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
        conn.close()
        
        payments = [
            {
                "id": r["id"],
                "transaction_id": r["payment_id"],
                "username": r["username"],
                "amount": r["amount"],
                "status": r["status"],
                "created_at": r["created_at"]
            }
            for r in rows
        ]
        return jsonify(payments)
    except Exception as e:
        logger.error(f"Admin payments error: {e}")
        return jsonify(success=False, message="Payments fetch failed"), 500


@app.route("/admin/analytics/revenue")
@require_role(['admin'])
def admin_analytics_revenue():
    """Fixed: Get revenue analytics for charts - required by admin.html"""
    try:
        conn = db()
        
        # Revenue by day (last 7 days)
        days = []
        values = []
        for i in range(6, -1, -1):
            date = (datetime.now() - timedelta(days=i)).date().isoformat()
            count = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) as c FROM payments WHERE created_at LIKE ?",
                (f"{date}%",)
            ).fetchone()[0]
            days.append(date)
            values.append(count)
        
        conn.close()
        return jsonify(labels=days, values=values)
    except Exception as e:
        logger.error(f"Revenue analytics error: {e}")
        return jsonify(labels=[], values=[]), 500


@app.route("/admin/analytics/users")
@require_role(['admin'])
def admin_analytics_users():
    """Fixed: Get user growth analytics for charts - required by admin.html"""
    try:
        conn = db()
        
        # New users by day (last 7 days)
        days = []
        values = []
        for i in range(6, -1, -1):
            date = (datetime.now() - timedelta(days=i)).date().isoformat()
            count = conn.execute(
                "SELECT COUNT(*) as c FROM users WHERE created_at LIKE ?",
                (f"{date}%",)
            ).fetchone()[0]
            days.append(date)
            values.append(count)
        
        conn.close()
        return jsonify(labels=days, values=values)
    except Exception as e:
        logger.error(f"User analytics error: {e}")
        return jsonify(labels=[], values=[]), 500


# -------------------------
# GAME LISTS FOR FREE/PAID TIERS
# -------------------------
FREE_GAME_TITLES = [
    "Snake", "Tetris", "Pacman", "Flappy Bird", "Space Invaders", "Brick Breaker", "Asteroids", "Neon Runner", "Endless Jump", "Coin Dash", "Dino Run", "Galaxy Shooter", "Fruit Ninja Clone", "Bubble Pop", "Helix Jump", "Stack Tower", "Temple Escape", "Zombie Rush", "Jetpack Dash", "Color Switch",
    "2048", "Sudoku", "Minesweeper", "Nonogram", "Word Search", "Crossword", "Mahjong", "Candy Match", "Jewel Crush", "Water Sort", "Pipe Connect", "Ball Sort", "Number Merge", "Chess Puzzle", "Memory Flip", "Jigsaw Puzzle", "Unblock Me", "Sliding Puzzle", "Hangman", "Logic Grid",
    "Neon Racer", "Drift Legends", "Highway Rider", "Bike Stunt", "Monster Truck", "Formula Speed", "Traffic Racer", "Offroad Jeep", "Dirt Bike MX", "Car Parking", "Police Chase", "Desert Rally", "Boat Racing", "Plane Runway Race", "Hovercraft Race",
    "Tank Battle", "Zombie Shooter", "Stickman Fight", "Sniper Arena", "Tower Defense", "Castle Defense", "Robot War", "Alien Attack", "Ninja Slash", "Samurai Dash", "Battle Royale Mini", "FPS Arena", "Space War", "Laser Defender", "Boss Rush",
    "Chess", "Checkers", "Ludo", "Mancala", "Sea Battle", "Tiny Tycoon", "Farm Builder", "City Builder", "Restaurant Manager", "Airport Simulator", "Idle Factory", "Business Empire", "Kingdom Defense", "Civilization Mini", "Empire Wars",
    "Coloring Game", "Math Quiz", "Typing Speed Test", "Animal Puzzle", "Dress Up Game", "Cooking Game", "Doctor Kids", "Baby Care", "House Decor", "Pet Salon", "Fruit Slice", "Balloon Pop", "Toy Car Race", "Jumping Frog", "Fishing Fun"
]
FREE_GAME_CATEGORIES = (
    ["Arcade"] * 20 +
    ["Puzzle"] * 20 +
    ["Racing"] * 15 +
    ["Action"] * 15 +
    ["Strategy"] * 15 +
    ["Casual"] * 15
)

FREE_GAMES = [
    {
        "id": idx,
        "name": title,
        "description": f"{title} is one of the best iDev Free HTML5 Games in the {FREE_GAME_CATEGORIES[idx - 1]} category, ready to play via iframe.",
        "source": "iDev Free HTML5 Games",
        "category": FREE_GAME_CATEGORIES[idx - 1],
        "url": f"https://idevfreehtml5games.com/embed/{title.replace(' ', '-').lower()}",
        "image": f"https://via.placeholder.com/400x225/111827/ffffff?text={title.replace(' ', '+')}",
        "rating": round(4.0 + ((idx - 1) % 5) * 0.15, 1),
        "players": "1 Player",
        "premium": False
    }
    for idx, title in enumerate(FREE_GAME_TITLES, start=1)
]

PAID_GAME_TITLES = [
    "Shadow Frontier", "Empire Rising", "Titan Legacy", "Dragonfall", "Quantum Rift",
    "Eclipse Horizon", "Warborn Dynasty", "Apex Legends", "Nova Assault", "Valkyrie Protocol",
    "Crimson Odyssey", "Feral Harvest", "Iron Vanguard", "Celestial Siege", "Midnight Outlaws",
    "Phoenix Reborn", "Obsidian Falls", "Rogue Chronicles", "Aether Rift", "Stormfall",
    "Neon Uprising", "Glacier Guard", "Aurora Strike", "Skyforge", "Legacy of Terra",
    "Mystic Reign", "Cyber Dominion", "Runeworld", "Savage Frontier", "Titanfall Saga",
    "Eternal Crusade", "Solar Rebellion", "Nocturne Drift", "Ironclad Legends", "Pulse Breaker",
    "Vanguard Rising", "Dragonspire", "Arcane Dominion", "Shadow Trail", "Nightfall Protocol",
    "Dawn of Heroes", "Abyssal Quest", "Thunderforge", "Stellar Empire", "Warpath Vanguard",
    "Phantom Fleet", "Riftwalker", "Genesis Odyssey", "Arcadia Rising", "Dominion Fall"
]
PAID_GAME_GENRES = ["Action RPG", "Strategy", "Adventure", "Sci-Fi", "Fantasy"]

PAID_GAMES = [
    {
        "id": 100 + idx,
        "name": title,
        "description": f"{title} delivers premium immersive gameplay with deep progression and cinematic presentation.",
        "developer": "DreamByte Studios",
        "genre": PAID_GAME_GENRES[(idx - 1) % len(PAID_GAME_GENRES)],
        "size": f"{30 + ((idx - 1) % 5) * 10} GB",
        "image": f"https://via.placeholder.com/400x225/{100 + idx:02x}{80 + idx:02x}/ffffff?text={title.replace(' ', '+')}",
        "rating": round(4.2 + ((idx - 1) % 4) * 0.15, 1),
        "installed": False,
        "executable": f"C:\\Games\\{title.replace(' ', '')}\\bin\\{title.replace(' ', '')}.exe",
        "screenshots": [
            f"https://via.placeholder.com/800x450?text={title.replace(' ', '+')}",
            f"https://via.placeholder.com/800x450?text={title.replace(' ', '+')}+2"
        ]
    }
    for idx, title in enumerate(PAID_GAME_TITLES, start=1)
]

@app.route("/api/games/free")
@require_auth
def get_free_games():
    """Fixed: Get list of free games - required by free.html"""
    try:
        return jsonify(FREE_GAMES)
    except Exception as e:
        logger.error(f"Free games error: {e}")
        return jsonify([]), 500


@app.route("/api/games/paid")
@require_auth
def get_paid_games():
    """Fixed: Get list of paid games - requires ultra/admin role - required by paid.html"""
    try:
        if request.user_role not in ['ultra', 'admin', 'owner']:
            return jsonify(success=False, message="Ultra premium access required"), 403
        return jsonify(PAID_GAMES)
    except Exception as e:
        logger.error(f"Paid games error: {e}")
        return jsonify(success=False, message="Paid games fetch failed"), 500


# -------------------------
# ADMIN ANALYTICS (REQUIRES ADMIN ROLE)
# -------------------------
@app.route("/admin/revenue")
@require_role(['admin'])
def revenue_stats():
    """Get revenue analytics"""
    try:
        conn = db()
        
        # Total revenue by role
        revenue_by_role = conn.execute("""
            SELECT new_role, COUNT(*) as transactions, COALESCE(SUM(amount), 0) as total
            FROM payments
            GROUP BY new_role
            ORDER BY total DESC
        """).fetchall()
        
        # Monthly revenue (last 30 days)
        thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
        monthly_revenue = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as c FROM payments WHERE created_at > ?",
            (thirty_days_ago,)
        ).fetchone()[0]
        
        # Average transaction value
        avg_transaction = conn.execute(
            "SELECT COALESCE(AVG(amount), 0) as c FROM payments"
        ).fetchone()[0]
        
        # Total revenue
        total_revenue = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as c FROM payments"
        ).fetchone()[0]
        
        conn.close()
        
        revenue_breakdown = [
            {"role": r["new_role"], "transactions": r["transactions"], "total": r["total"]}
            for r in revenue_by_role
        ]
        
        return jsonify(
            total_revenue=total_revenue,
            monthly_revenue=monthly_revenue,
            average_transaction=avg_transaction,
            revenue_by_role=revenue_breakdown
        )
    except Exception as e:
        logger.error(f"Revenue stats error: {e}")
        return jsonify(success=False), 500


@app.route("/admin/top-games")
@require_role(['admin'])
def top_games():
    """Get top launched games"""
    try:
        conn = db()
        
        # Get top launched games by aggregating recent games from all users
        all_users = conn.execute("SELECT recent FROM users").fetchall()
        
        game_counts = {}
        for user in all_users:
            recent_games = json.loads(user["recent"] or "[]")
            for game in recent_games:
                game_counts[game] = game_counts.get(game, 0) + 1
        
        # Sort by count descending
        top_games_list = sorted(
            [{"game": game, "launches": count} for game, count in game_counts.items()],
            key=lambda x: x["launches"],
            reverse=True
        )[:20]  # Top 20 games
        
        # User engagement metrics
        avg_games_per_user = len(game_counts) / max(conn.execute("SELECT COUNT(*) as c FROM users").fetchone()[0], 1)
        
        conn.close()
        
        return jsonify(
            top_games=top_games_list,
            unique_games_played=len(game_counts),
            avg_games_per_user=round(avg_games_per_user, 2)
        )
    except Exception as e:
        logger.error(f"Top games error: {e}")
        return jsonify(success=False), 500


@app.route("/admin/user-activity")
@require_role(['admin'])
def user_activity():
    """Get user activity analytics"""
    try:
        conn = db()
        
        # User distribution by role
        role_distribution = conn.execute("""
            SELECT role, COUNT(*) as count
            FROM users
            GROUP BY role
        """).fetchall()
        
        # Average launches per user
        avg_launches = conn.execute(
            "SELECT COALESCE(AVG(launch_count), 0) as c FROM users"
        ).fetchone()[0]
        
        # Users with most launches
        top_players = conn.execute("""
            SELECT username, launch_count, role
            FROM users
            ORDER BY launch_count DESC
            LIMIT 10
        """).fetchall()
        
        conn.close()
        
        return jsonify(
            role_distribution=[
                {"role": r["role"], "count": r["count"]}
                for r in role_distribution
            ],
            average_launches_per_user=round(avg_launches, 2),
            top_players=[
                {"username": r["username"], "launches": r["launch_count"], "role": r["role"]}
                for r in top_players
            ]
        )
    except Exception as e:
        logger.error(f"User activity error: {e}")
        return jsonify(success=False), 500


# -------------------------
# ERROR HANDLERS
# -------------------------
@app.errorhandler(404)
def not_found(e):
    """Fixed: Handle 404 errors"""
    logger.warning(f"404 error: {request.path}")
    return jsonify(success=False, message="Endpoint not found"), 404


@app.errorhandler(500)
def internal_error(e):
    """Fixed: Handle 500 errors with traceback"""
    logger.error(f"500 error: {str(e)}\n{traceback.format_exc()}")
    return jsonify(success=False, message="Internal server error"), 500


@app.before_request
def log_request():
    """Log all incoming requests"""
    logger.debug(f"{request.method} {request.path}")


@app.after_request  
def set_headers(response):
    """Fixed: Set security headers on all responses"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    return response


if __name__ == "__main__":
    # Fixed: Production configuration with proper startup logging
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("DEBUG", "false").lower() == "true"
    environment = os.getenv("ENVIRONMENT", "development")

    logger.info("=" * 70)
    logger.info("🎮 GameLauncher Pro - Production Backend Server")
    logger.info("=" * 70)
    logger.info(f"✓ Environment: {environment}")
    logger.info(f"✓ Port: {port}")
    logger.info(f"✓ Debug Mode: {debug}")
    logger.info(f"✓ Database: {DB}")
    logger.info(f"✓ Flask App: INITIALIZED")
    logger.info(f"✓ SocketIO (WebSocket): INITIALIZED")
    logger.info(f"✓ JWT Authentication: ENABLED")
    logger.info(f"✓ CORS: ENABLED")
    logger.info("=" * 70)

    # Fixed: Use socketio.run for WebSocket support
    try:
        socketio.run(
            app,
            host="0.0.0.0",
            port=port,
            debug=debug,
            use_reloader=False
        )
    except Exception as e:
        logger.error(f"Failed to start server: {e}\n{traceback.format_exc()}")
        raise
