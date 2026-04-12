# Game Launcher API Reference

## Table of Contents
1. Authentication
2. User Data & Cloud Sync
3. Game Launching
4. Multiplayer Lobbies
5. Payments
6. OTA Updates
7. Admin Analytics

---

## 1. Authentication Endpoints

### Sign Up
```http
POST /signup
Content-Type: application/json

{
  "username": "player1",
  "password": "secure_password"
}
```
**Response (201)**:
```json
{
  "success": true,
  "token": "eyJhbGc...",
  "username": "player1",
  "role": "free"
}
```

### Login
```http
POST /login
Content-Type: application/json

{
  "username": "player1",
  "password": "secure_password"
}
```
**Response (200)**:
```json
{
  "success": true,
  "token": "eyJhbGc...",
  "username": "player1",
  "role": "free"
}
```

---

## 2. Cloud Sync (Requires JWT Auth)

### Save Favorites & Recent Games
```http
POST /sync/save
Authorization: Bearer <token>
Content-Type: application/json

{
  "favorites": ["game1", "game2"],
  "recent": ["game3", "game4", "game5"]
}
```
**Response (200)**:
```json
{
  "success": true
}
```

### Load User Data
```http
GET /sync/load/player1
Authorization: Bearer <token>
```
**Response (200)**:
```json
{
  "success": true,
  "favorites": ["game1", "game2"],
  "recent": ["game3", "game4", "game5"],
  "role": "free",
  "launch_count": 42
}
```

---

## 3. Game Launching (Requires JWT Auth)

### Track Game Launch
```http
POST /launch
Authorization: Bearer <token>
Content-Type: application/json

{
  "game": "game_id_123"
}
```
**Response (200)**:
```json
{
  "success": true
}
```

---

## 4. Multiplayer Lobbies (Requires JWT Auth)

### Create Lobby (Max 4 Players)
```http
POST /lobby/create
Authorization: Bearer <token>
Content-Type: application/json

{
  "host": "player1",
  "room_code": "ABC123"
}
```
**Response (200)**:
```json
{
  "success": true
}
```

### Join Lobby
```http
POST /lobby/join
Authorization: Bearer <token>
Content-Type: application/json

{
  "room_code": "ABC123"
}
```
**Response (200)**:
```json
{
  "success": true,
  "players": ["player1", "player2", "player3"]
}
```

**Error Responses**:
- `404`: Lobby not found
- `400`: Already in lobby OR Lobby is full (max 4)

### Leave Lobby
```http
POST /lobby/leave
Authorization: Bearer <token>
Content-Type: application/json

{
  "room_code": "ABC123"
}
```
**Response (200)**:
```json
{
  "success": true,
  "players": ["player1", "player3"]
}
```

**Behavior**:
- If all players leave, lobby is deleted
- If host leaves with others present, host role transfers to first remaining player

---

## 5. Payments (Requires JWT Auth)

### Verify Payment
```http
POST /payment/verify
Authorization: Bearer <token>
Content-Type: application/json

{
  "order_id": "order_12345",
  "payment_id": "pay_67890",
  "signature": "hmac_sha256_signature",
  "amount": 299
}
```

**Signature Generation**:
```
message = "{order_id}|{payment_id}"
signature = HMAC-SHA256(message, RAZORPAY_KEY_SECRET).hexdigest()
```

**Response (200)**:
```json
{
  "success": true,
  "new_role": "paid"  // or "ultra" for amounts >= 299
}
```

**Error Responses**:
- `400`: Missing fields OR payment already processed
- `403`: Invalid signature

### Get Payment History
```http
GET /payment/history
Authorization: Bearer <token>
```
**Response (200)**:
```json
{
  "success": true,
  "payments": [
    {
      "id": 1,
      "payment_id": "pay_67890",
      "amount": 299,
      "role": "paid",
      "date": "2026-04-11T10:30:45.123456"
    }
  ]
}
```

---

## 6. OTA Updates

### Get Latest Version
```http
GET /version
```
**Response (200)**:
```json
{
  "version": "2.1.0",
  "download": "https://cdn.example.com/GameLauncher_2.1.0.exe",
  "checksum": "sha256_hash_of_file",
  "file_size": 52428800,
  "signature": "hmac_sha256_signature"
}
```

**Signature Verification**:
```
message = "{version}|{download}|{checksum}"
expected_sig = HMAC-SHA256(message, JWT_SECRET_KEY).hexdigest()
verify(expected_sig == signature)
```

### Get Version History
```http
GET /version/history
```
**Response (200)**:
```json
{
  "success": true,
  "history": [
    {
      "version": "2.1.0",
      "release_date": "2026-04-11T12:00:00",
      "is_active": true,
      "can_rollback": true
    },
    {
      "version": "2.0.0",
      "release_date": "2026-04-01T10:00:00",
      "is_active": false,
      "can_rollback": true
    }
  ]
}
```

### Rollback to Previous Version
```http
POST /version/rollback
Content-Type: application/json

{
  "version": "2.0.0"
}
```
**Response (200)**:
```json
{
  "success": true,
  "version": "2.0.0",
  "download": "https://cdn.example.com/GameLauncher_2.0.0.exe",
  "checksum": "sha256_hash_of_file",
  "file_size": 51380000,
  "signature": "hmac_sha256_signature"
}
```

**Error Responses**:
- `400`: Version not specified
- `404`: Version not found OR not rollback eligible

### Register New Version (Admin)
```http
POST /version/register
Content-Type: application/json

{
  "version": "2.2.0",
  "download_url": "https://cdn.example.com/GameLauncher_2.2.0.exe",
  "checksum": "sha256_hash_of_new_file",
  "file_size": 53477376,
  "is_active": 1,
  "is_rollback_eligible": 1
}
```
**Response (200)**:
```json
{
  "success": true,
  "version": "2.2.0"
}
```

### Get Patch Notes
```http
GET /patch-notes
```
**Response (200)**:
```json
{
  "notes": [
    "AAA splash screen added",
    "Auto updater enabled",
    "Cloud sync upgraded",
    "Premium store enabled"
  ]
}
```

### Get Next Update Time
```http
GET /next-update
```
**Response (200)**:
```json
{
  "next_update": "2026-04-12T18:00:00",
  "display": "18:00"
}
```

---

## 7. Admin Analytics (Public - No Auth Required*)
*Recommendation: Protect with API key or admin auth in production

### Overall Stats
```http
GET /admin/stats
```
**Response (200)**:
```json
{
  "total_users": 1500,
  "paid_users": 350,
  "total_launches": 45000,
  "daily_active_users": 280,
  "total_revenue": 87500
}
```

### Revenue Analytics
```http
GET /admin/revenue
```
**Response (200)**:
```json
{
  "total_revenue": 87500,
  "monthly_revenue": 12300,
  "average_transaction": 250,
  "revenue_by_role": [
    {
      "role": "ultra",
      "transactions": 100,
      "total": 49900
    },
    {
      "role": "paid",
      "transactions": 250,
      "total": 37600
    }
  ]
}
```

### Top Games
```http
GET /admin/top-games
```
**Response (200)**:
```json
{
  "top_games": [
    {"game": "minecraft", "launches": 5200},
    {"game": "fortnite", "launches": 4800},
    {"game": "csgo", "launches": 3100}
  ],
  "unique_games_played": 487,
  "avg_games_per_user": 2.45
}
```

### User Activity
```http
GET /admin/user-activity
```
**Response (200)**:
```json
{
  "role_distribution": [
    {"role": "free", "count": 1150},
    {"role": "paid", "count": 250},
    {"role": "ultra", "count": 100}
  ],
  "average_launches_per_user": 30.0,
  "top_players": [
    {
      "username": "pro_gamer_1",
      "launches": 850,
      "role": "ultra"
    },
    {
      "username": "casual_player",
      "launches": 520,
      "role": "paid"
    }
  ]
}
```

---

## Error Codes

| Code | Message | Cause |
|------|---------|-------|
| 400 | Missing required fields | Invalid request body |
| 400 | Invalid authorization header | Malformed Bearer token |
| 401 | Missing authentication token | No Authorization header |
| 401 | Invalid or expired token | Token verification failed |
| 403 | Invalid payment signature | Signature mismatch |
| 403 | Unauthorized | User accessing another user's data |
| 404 | Endpoint not found | Invalid route |
| 404 | Lobby not found | Room code doesn't exist |
| 500 | Internal server error | Server-side exception |

---

## Rate Limiting Notes

Current implementation uses connection timeouts (10 seconds). For production, consider:
- Flask-Limiter for per-endpoint limits
- IP-based rate limiting via reverse proxy
- Token bucket algorithm for burst handling

## CORS Configuration

By default, all origins are allowed. Configure `ALLOWED_ORIGINS` environment variable:
```
ALLOWED_ORIGINS=http://localhost:3000,https://app.example.com
```
