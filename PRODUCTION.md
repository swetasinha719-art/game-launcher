# Game Launcher Backend - Production Documentation

## Architecture Overview

This Flask-based game launcher backend provides a complete game distribution platform with:
- **JWT Authentication**: Secure token-based user authentication
- **Multiplayer Lobbies**: 4-player max game lobbies with dynamic host management
- **Secure Payments**: Razorpay integration with signature verification
- **Admin Analytics**: Real-time stats on users, revenue, games, and activity
- **OTA Updates**: Signed update URLs with version rollback support
- **Cloud Sync**: User favorites and recent games across devices

## Installation & Setup

### Prerequisites
- Python 3.8+
- SQLite3
- pip

### Local Development
```bash
# Clone and setup
git clone <repo>
cd game-launcher

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Setup environment
copy .env.example .env
# Edit .env with local development values

# Run development server
python server.py
```

### Production Deployment

#### Using Gunicorn (Recommended)
```bash
# Install production server
pip install gunicorn

# Run with 4 workers (adjust based on CPU cores)
gunicorn -w 4 -b 0.0.0.0:5000 --timeout 120 server:app
```

#### Using Docker
```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
ENV ENVIRONMENT=production
EXPOSE 5000
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "server:app"]
```

## Environment Variables

### Required for Production
- `ENVIRONMENT=production` - Enable production mode
- `JWT_SECRET_KEY` - 32+ character random string (generate: `openssl rand -base64 32`)
- `RAZORPAY_KEY_SECRET` - Razorpay API secret key

### Optional Configuration
- `PORT=5000` - Server port
- `DATABASE_PATH=launcher.db` - Database file location
- `TOKEN_EXPIRY_HOURS=24` - JWT token expiry
- `ALLOWED_ORIGINS` - CORS origins (comma-separated)
- `DEBUG=false` - Disable debug mode

## API Endpoints

### Authentication
- `POST /signup` - Create account → returns JWT token
- `POST /login` - Login → returns JWT token

### Cloud Sync (Protected)
- `POST /sync/save` - Save favorites & recent games
- `GET /sync/load/<username>` - Load user data

### Game Launcher (Protected)
- `POST /launch` - Track game launch

### Multiplayer Lobbies (Protected)
- `POST /lobby/create` - Create 4-player lobby
- `POST /lobby/join` - Join lobby
- `POST /lobby/leave` - Leave lobby

### Payments (Protected)
- `POST /payment/verify` - Verify Razorpay payment with signature
- `GET /payment/history` - Get user's payment history

### OTA Updates
- `GET /version` - Get latest version with signed URL
- `GET /version/history` - Get rollback history
- `POST /version/rollback` - Rollback to previous version
- `POST /version/register` - Register new version

### Admin Analytics
- `GET /admin/stats` - Overview + daily active users + revenue
- `GET /admin/revenue` - Revenue breakdown & trends
- `GET /admin/top-games` - Most launched games
- `GET /admin/user-activity` - User engagement metrics

### Other
- `GET /patch-notes` - Release notes
- `GET /next-update` - Next scheduled update time
- `GET /store` - Game store listing

## Security Best Practices

### Already Implemented
✅ JWT token-based authentication (HS256, 24-hour expiry)
✅ HMAC-SHA256 signatures for payment verification
✅ HMAC-SHA256 signatures for OTA update URLs
✅ Constant-time string comparison (prevent timing attacks)
✅ User ownership verification (prevent cross-account access)
✅ Duplicate payment detection
✅ Rate limiting via connection timeouts
✅ Write-Ahead Logging (WAL) for concurrency
✅ Security headers (X-Content-Type-Options, X-Frame-Options, X-XSS-Protection)
✅ Request/response logging
✅ Thread-safe database connections

### Recommended Additional Steps
1. Use HTTPS/TLS in production
2. Implement API rate limiting (use Flask-Limiter)
3. Add database encryption for sensitive data
4. Implement request signing for mobile clients
5. Use reverse proxy (Nginx) with load balancing
6. Monitor logs and set up alerts
7. Regular security audits and dependency updates
8. Database backups (daily minimum)
9. Implement input validation middleware
10. Set up CI/CD with automated testing

## Database Schema

```
users
├── id (PK)
├── username (UNIQUE)
├── password (hashed)
├── role (free|paid|ultra)
├── favorites (JSON)
├── recent (JSON)
├── launch_count
└── last_login

payments
├── id (PK)
├── username (FK)
├── payment_id (UNIQUE)
├── amount
├── new_role
└── created_at

lobbies
├── id (PK)
├── room_code
├── host
└── players (JSON array, max 4)

store
├── id (PK)
├── title
├── image
├── price
└── download_url

versions
├── id (PK)
├── version (UNIQUE)
├── download_url
├── checksum
├── release_date
├── is_active
├── is_rollback_eligible
└── file_size
```

## Database Indices (Recommended)

```sql
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_role ON users(role);
CREATE INDEX idx_users_last_login ON users(last_login);
CREATE INDEX idx_payments_username ON payments(username);
CREATE INDEX idx_payments_created_at ON payments(created_at);
CREATE INDEX idx_lobbies_room_code ON lobbies(room_code);
CREATE INDEX idx_versions_is_active ON versions(is_active);
```

## Troubleshooting

### JWT Secret Key Not Set
```
ValueError: JWT_SECRET_KEY environment variable must be set for production
```
**Solution**: Set `JWT_SECRET_KEY` environment variable or set `ENVIRONMENT=development`

### Payment Signature Invalid
- Verify `RAZORPAY_KEY_SECRET` matches Razorpay settings
- Check signature format: `{order_id}|{payment_id}`

### Database Lock Errors
- Enable WAL mode (already configured)
- Increase connection timeout
- Reduce concurrent write operations

### Performance Issues
- Close database connections properly
- Check for N+1 query problems
- Monitor slow queries
- Use connection pooling in production

## Deployment Checklist

- [ ] Set all required environment variables
- [ ] Use strong JWT_SECRET_KEY (32+ chars, random)
- [ ] Verify RAZORPAY_KEY_SECRET is correct
- [ ] Set ENVIRONMENT=production
- [ ] Disable DEBUG mode
- [ ] Configure HTTPS/TLS
- [ ] Set up database backups
- [ ] Configure CORS ALLOWED_ORIGINS
- [ ] Set up monitoring and logging
- [ ] Test all payment flows
- [ ] Test OTA update flow
- [ ] Load test lobbies feature
- [ ] Verify admin analytics queries
- [ ] Set up SSL certificates
- [ ] Configure reverse proxy (Nginx)
- [ ] Set up CI/CD pipeline
- [ ] Create admin user
- [ ] Test user creation and authentication
- [ ] Verify cloud sync functionality

## Monitoring & Logs

The server logs to stdout with INFO level by default. For production:
- Ship logs to centralized logging service (ELK, Datadog, etc.)
- Set up alerts for errors and warnings
- Monitor database size and performance
- Track authentication failures
- Monitor payment processing success rate
- Alert on payment signature failures
- Track version update rollback events

## Support & Maintenance

For production issues:
1. Check server logs first
2. Verify all environment variables are set
3. Ensure database has adequate space
4. Check JWT_SECRET_KEY hasn't changed
5. Verify payment gateway credentials
6. Monitor database performance
7. Regular backups of launcher.db
