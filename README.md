# 🎮 GameLauncher Pro - Complete Game Launcher System

**Version 2.1.0** - April 11, 2026

A complete, production-ready game launcher with AAA UI, real-time multiplayer, premium store, and automatic updates.

## ✨ Features

### 🔐 Authentication & Security
- JWT-based authentication with refresh tokens
- Secure password hashing with Werkzeug
- Role-based access control (Free/Paid/Ultra/Admin)
- Email verification support

### 🎮 Game Management
- Dynamic game library from JSON configuration
- Role-based game access (Free vs Premium)
- Game favorites and recent tracking
- Embedded game playback
- Launch statistics tracking

### 👥 Real-time Multiplayer
- WebSocket-powered lobby system
- Real-time chat in lobbies
- Player join/leave notifications
- Lobby filtering and search
- Private/public lobby support

### 🛒 Premium Store
- Razorpay payment integration
- Subscription management
- Purchase history tracking
- Dynamic pricing and promotions

### 📊 Admin Analytics
- User statistics dashboard
- Revenue analytics
- Game popularity metrics
- Payment tracking

### ⬆️ Auto Updates
- Background update checking
- Secure update downloads
- Version management system
- Force update capabilities

### 🎨 AAA UI/UX
- Dark gaming theme
- Responsive design
- Loading animations
- Toast notifications
- Smooth transitions

## 🚀 Quick Start

### Development Mode
```bash
# Install dependencies
pip install -r requirements.txt

# Run the server
python server.py
```

### Production Build
```bash
# Build executable
./build.bat

# Or manually
pyinstaller --onefile --icon app.ico server.py
```

### Access the Application
- **Frontend**: http://localhost:5000
- **API Docs**: http://localhost:5000 (Swagger UI planned)

## 📁 Project Structure

```
game-launcher/
├── server.py              # Main Flask application
├── server.spec            # PyInstaller configuration
├── requirements.txt       # Python dependencies
├── build.bat             # Build script
├── updater.bat           # Update downloader
├── app.ico               # Application icon
├── launcher.db           # SQLite database
├── static/               # Frontend assets
│   ├── index.html        # Main dashboard
│   ├── login.html        # Authentication
│   ├── style.css         # AAA styling
│   ├── script.js         # Frontend logic
│   └── games.json        # Game configuration
└── build/                # PyInstaller output
    └── GameLauncherPro/  # Built executable
```

## 🔧 API Endpoints

### Authentication
- `POST /login` - User login
- `POST /signup` - User registration
- `POST /refresh` - Refresh access token
- `POST /logout` - User logout

### User Management
- `GET /profile` - Get user profile
- `POST /sync/save` - Save user data
- `GET /sync/load/<username>` - Load user data

### Games
- `GET /api/games/free` - Get free games
- `GET /api/games/paid` - Get premium games
- `POST /api/launch` - Track game launch

### Store & Payments
- `GET /store` - Get store items
- `POST /payment/verify` - Verify payment
- `GET /payment/history` - Payment history

### Multiplayer
- `POST /lobby/create` - Create lobby
- `POST /lobby/join` - Join lobby
- `POST /lobby/leave` - Leave lobby
- `GET /lobby/list` - List lobbies

### Updates
- `GET /version` - Get current version
- `GET /version/check` - Check for updates
- `GET /GameLauncherPro_Update.exe` - Download update

### Admin (Requires Admin Role)
- `GET /admin/stats` - Dashboard statistics
- `GET /admin/users` - User management
- `GET /admin/payments` - Payment analytics
- `GET /admin/revenue` - Revenue analytics

## 🔒 Security Features

- **JWT Authentication**: Secure token-based auth
- **Password Security**: PBKDF2 hashing with salt
- **CORS Protection**: Configurable origins
- **Input Validation**: Comprehensive client/server validation
- **SQL Injection Protection**: Parameterized queries
- **XSS Protection**: Content Security Policy headers

## 🎨 UI Components

### Loading States
- Global loading screen
- Button loading indicators
- Progressive content loading

### Notifications
- Toast notifications system
- Update notifications
- Real-time alerts

### Responsive Design
- Mobile-first approach
- Tablet optimization
- Desktop enhancement

## 🔄 WebSocket Events

### Client → Server
- `join_lobby` - Join a lobby
- `leave_lobby` - Leave current lobby
- `lobby_message` - Send chat message
- `lobby_update` - Update lobby state

### Server → Client
- `lobby_joined` - Lobby join confirmation
- `player_joined` - New player notification
- `player_left` - Player departure notification
- `chat_message` - Chat message broadcast
- `lobby_updated` - Lobby state change

## 🗄️ Database Schema

### Users Table
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE,
    password TEXT NOT NULL,
    role TEXT DEFAULT 'free',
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
);
```

### Other Tables
- `payments` - Payment transactions
- `lobbies` - Multiplayer lobbies
- `store` - Game store items
- `versions` - Update versions
- `purchases` - User purchases

## 🚀 Deployment

### Environment Variables
```bash
# Required for production
JWT_SECRET_KEY=your-secret-key
RAZORPAY_KEY_SECRET=your-razorpay-secret

# Optional
ENVIRONMENT=production
PORT=5000
DATABASE_PATH=launcher.db
ALLOWED_ORIGINS=*
```

### Production Server
```bash
# Using Gunicorn (recommended)
gunicorn -w 4 -b 0.0.0.0:5000 server:app

# Or with SocketIO support
gunicorn -k geventwebsocket -w 1 -b 0.0.0.0:5000 server:app
```

## 🛠️ Development

### Adding New Games
Edit `static/games.json`:
```json
[
    {
        "name": "New Game",
        "type": "free",
        "url": "https://example.com/game",
        "img": "https://example.com/image.png"
    }
]
```

### Customizing UI
- Colors: Edit CSS custom properties in `style.css`
- Layout: Modify grid systems in `index.html`
- Behavior: Update JavaScript classes in `script.js`

### Database Migrations
The system auto-creates tables on startup. For schema changes:
1. Update the `init_db()` function in `server.py`
2. Restart the server
3. Existing data is preserved

## 📊 Monitoring

### Logs
- All server activity logged to console
- Error tracking with stack traces
- WebSocket connection monitoring

### Performance
- Database connection pooling
- Query optimization with indexes
- Static file caching headers

## 🐛 Troubleshooting

### Common Issues

**Server won't start:**
- Check port 5000 availability
- Verify Python dependencies
- Check database file permissions

**WebSocket connection fails:**
- Ensure modern browser support
- Check firewall settings
- Verify SocketIO client version

**Update download fails:**
- Check file permissions in build directory
- Verify PyInstaller build completed
- Check antivirus software

**Database errors:**
- Ensure SQLite3 is available
- Check database file integrity
- Verify migration scripts

## 📈 Roadmap

### Planned Features
- [ ] Discord integration
- [ ] Steam workshop support
- [ ] Cloud save synchronization
- [ ] Tournament system
- [ ] Mobile app companion
- [ ] Voice chat integration
- [ ] Mod support
- [ ] Achievement system

### Performance Improvements
- [ ] Redis caching layer
- [ ] CDN for static assets
- [ ] Database connection pooling
- [ ] Horizontal scaling support

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Flask & Flask-SocketIO for the web framework
- SQLite for lightweight database
- PyInstaller for executable builds
- Razorpay for payment processing
- CrazyGames for game embeds

---

**Built with ❤️ for gamers, by gamers.**