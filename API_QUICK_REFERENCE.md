# Quick Reference Guide

## 🚀 Server Commands

### Development
```bash
python server.py          # Run on localhost:5000 (debug mode)
```

### Production
```bash
gunicorn -w 4 -b 0.0.0.0:5000 server:app
```

### Environment Setup
```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy example config
copy .env.example .env

# Generate JWT secret
openssl rand -base64 32
```

---

## 🔐 Authentication Flow

### 1. Register & Get Token
```bash
curl -X POST http://localhost:5000/signup \
  -H "Content-Type: application/json" \
  -d '{
    "username": "player1",
    "password": "password123"
  }'

# Response: { "success": true, "token": "eyJ...", "username": "player1", "role": "free" }
```

### 2. Use Token for Protected Routes
```bash
curl -X POST http://localhost:5000/lobby/create \
  -H "Authorization: Bearer eyJ..." \
  -H "Content-Type: application/json" \
  -d '{
    "host": "player1",
    "room_code": "ABC123"
  }'
```

---

## 📝 Common API Calls

### Login
```bash
POST /login
{
  "username": "player1",
  "password": "password123"
}
```

### Save Cloud Data
```bash
POST /sync/save
Authorization: Bearer {token}
{
  "favorites": ["game1", "game2"],
  "recent": ["game3"]
}
```

### Track Game Launch
```bash
POST /launch
Authorization: Bearer {token}
{
  "game": "minecraft"
}
```

### Create Lobby
```bash
POST /lobby/create
Authorization: Bearer {token}
{
  "host": "player1",
  "room_code": "ABC123"
}
```

### Join Lobby
```bash
POST /lobby/join
Authorization: Bearer {token}
{
  "room_code": "ABC123"
}
```

### Verify Payment
```bash
POST /payment/verify
Authorization: Bearer {token}
{
  "order_id": "order_12345",
  "payment_id": "pay_67890",
  "signature": "hmac_signature_here",
  "amount": 299
}
```

### Check for Updates
```bash
GET /version

Response:
{
  "version": "2.1.0",
  "download": "https://...",
  "checksum": "sha256hash",
  "file_size": 52428800,
  "signature": "hmac_signature"
}
```

### Get Admin Stats
```bash
GET /admin/stats

Response:
{
  "total_users": 1500,
  "paid_users": 350,
  "total_launches": 45000,
  "daily_active_users": 280,
  "total_revenue": 87500
}
```

---

## 🔑 Signature Generation

### Payment Signature (Razorpay)
```python
import hmac
import hashlib

order_id = "order_12345"
payment_id = "pay_67890"
secret = "RAZORPAY_KEY_SECRET"

message = f"{order_id}|{payment_id}"
signature = hmac.new(
    secret.encode(),
    message.encode(),
    hashlib.sha256
).hexdigest()
```

### OTA Update Signature (JWT)
```python
import hmac
import hashlib

version = "2.1.0"
download_url = "https://..."
checksum = "sha256hash"
secret = "JWT_SECRET_KEY"

message = f"{version}|{download_url}|{checksum}"
signature = hmac.new(
    secret.encode(),
    message.encode(),
    hashlib.sha256
).hexdigest()
```

---

## 🗂️ Environment Variables

```bash
# Required
ENVIRONMENT=production              # or development
JWT_SECRET_KEY=your-32-char-key     # openssl rand -base64 32
RAZORPAY_KEY_SECRET=your-secret

# Optional (defaults shown)
PORT=5000
DEBUG=false
DATABASE_PATH=launcher.db
TOKEN_EXPIRY_HOURS=24
ALLOWED_ORIGINS=*                   # comma-separated: http://localhost:3000,https://example.com
```

---

## 📊 Database Info

### Connection
```python
import sqlite3

conn = sqlite3.connect("launcher.db")
cursor = conn.cursor()

# Query example
cursor.execute("SELECT * FROM users WHERE username = ?", ("player1",))
```

### Tables
- `users` - User accounts with role & stats
- `payments` - Payment records
- `lobbies` - Active multiplayer lobbies
- `store` - Game store listings
- `versions` - Version history for OTA

---

## 🐛 Common Issues & Fixes

### "JWT_SECRET_KEY not set"
```bash
# Fix: Set environment variable
export JWT_SECRET_KEY=$(openssl rand -base64 32)
# Or in .env file:
JWT_SECRET_KEY=your-random-string-here
```

### "Invalid authorization header"
```bash
# Wrong: Authorization: eyJ...
# Correct: Authorization: Bearer eyJ...
```

### "Invalid payment signature"
```python
# Check signature format
message = f"{order_id}|{payment_id}"  # Not "order_id|payment_id"

# Check secret key matches Razorpay settings
# Regenerate signature if needed
```

### "Lobby is full"
```bash
# Lobbies limited to 4 players max
# Create new lobby or wait for player to leave
```

### "Database locked"
```bash
# WAL mode should prevent this
# Increase timeout in code if needed
# Check for long-running queries
```

---

## 📈 Performance Tips

### Database
- Indexed fields: username, role, last_login, created_at, room_code
- WAL mode enabled for concurrent write
- Connection timeout: 10 seconds

### API
- Threaded mode enabled (multiple workers)
- Use Gunicorn with 4+ workers in production
- Enable gzip compression in reverse proxy

### Analytics
- Results cached in memory (recommended)
- Queries use GROUP BY for efficiency
- Consider Redis for high-traffic scenarios

---

## 🔒 Security Checklist

- [ ] JWT_SECRET_KEY is 32+ random characters
- [ ] RAZORPAY_KEY_SECRET is set correctly
- [ ] DEBUG=false in production
- [ ] ENVIRONMENT=production set
- [ ] HTTPS/TLS enabled on reverse proxy
- [ ] ALLOWED_ORIGINS configured for CORS
- [ ] Database backups configured
- [ ] Logs sent to centralized service
- [ ] API rate limiting configured
- [ ] Monitoring & alerts set up

---

## 📚 Documentation Files

| File | Purpose | Lines |
|------|---------|-------|
| PRODUCTION.md | Deployment & setup guide | 200+ |
| API_REFERENCE.md | Complete API documentation | 300+ |
| REFACTOR_SUMMARY.md | Status & features overview | 200+ |
| IMPLEMENTATION_STATUS.md | Detailed checklist | 200+ |
| API_QUICK_REFERENCE.md | This file | 250+ |

---

## 🎯 Next Steps

1. **Development**
   - Set JWT_SECRET_KEY
   - Run `python server.py`
   - Test endpoints with curl/Postman

2. **Production**
   - Deploy with Gunicorn
   - Configure Nginx reverse proxy
   - Set up HTTPS/TLS
   - Enable monitoring

3. **Integration**
   - Integrate mobile app with API
   - Implement payment flow
   - Set up analytics dashboard
   - Configure automatic updates

---

## 💡 Example: Full Auth Flow

```bash
# 1. Register
curl -X POST http://localhost:5000/signup \
  -H "Content-Type: application/json" \
  -d '{"username":"newplayer","password":"pass123"}'

# Response: {"success":true,"token":"eyJ...","role":"free"}

# 2. Save to store TOKEN=eyJ...

# 3. Create lobby
curl -X POST http://localhost:5000/lobby/create \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"host":"newplayer","room_code":"XYZ789"}'

# 4. Join lobby (from another client)
curl -X POST http://localhost:5000/lobby/join \
  -H "Authorization: Bearer $TOKEN2" \
  -H "Content-Type: application/json" \
  -d '{"room_code":"XYZ789"}'

# 5. Track game launch
curl -X POST http://localhost:5000/launch \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"game":"minecraft"}'

# 6. Get admin stats
curl http://localhost:5000/admin/stats
```

---

## 📞 Support Resources

- **Documentation**: See .md files in project root
- **API Spec**: API_REFERENCE.md (300+ lines)
- **Deployment**: PRODUCTION.md (200+ lines)
- **Issues**: Check PRODUCTION.md troubleshooting section

---

**Last Updated**: April 11, 2026
**Version**: 2.0.0
**Status**: Production-Ready ✅
