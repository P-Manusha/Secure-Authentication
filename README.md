# SecureAuth 🔐

A full-stack authentication and user management system built with **React, FastAPI, and PostgreSQL**

**Live Demo:** [SecureAuth](https://secure-authentication-mqo3.onrender.com)

---

## ✨ Features

### Authentication & Account Security
- User registration with email verification (8-digit code or verification link).
- Password reset through email.
- Argon2 password hashing.
- Password strength and security rules.
- JWT-based authentication with 15-minute access tokens.
- Rotating refresh tokens stored in HttpOnly cookies.
- Two-factor authentication (2FA) using an authenticator app.
- Recovery codes for two-factor authentication.

### Session & Login Management
- Automatic account lockout after 5 failed login attempts.
- Rate limiting for registration and login.
- Active session management.
- Revoke individual device sessions or all active sessions.
- Login history tracking.
- Security alerts and audit logs.

### Role-Based Access Control
- **User:** Standard account access.
- **Manager:** View registered users.
- **Admin:** Manage user roles, account status, and audit logs.

### User Interface
- Responsive design.
- Modern authentication interface.
- User and admin dashboards.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| ORM | SQLAlchemy |
| Database | PostgreSQL (Production), SQLite (Local) |
| Authentication | JWT, Argon2 |
| Two-Factor Authentication | TOTP |
| Email Service | Brevo API |
| Deployment | Docker, Render |
| Database Hosting | Neon |

---
## 🔑 Environment Variables

| Variable | Description |
|---|---|
| `JWT_SECRET` | Secret key used to sign JWT tokens (minimum 32 characters). |
| `TOTP_KEY` | Fernet key used to encrypt 2FA secrets. |
| `DATABASE_URL` | PostgreSQL connection string. Leave unset to use SQLite locally. |
| `BREVO_API_KEY` | API key used to send emails through Brevo. |
| `MAIL_FROM` | Verified sender email address in Brevo. |
| `APP_URL` | Application URL used when generating email verification and password reset links. |
| `ADMIN_EMAIL` | Email address that receives admin privileges when the account logs in. |


---

## 📁 Project Structure

```text
SecureAuth/
│
├── backend/
│   ├── app/
│   │   ├── Authentication
│   │   ├── Sessions
│   │   ├── Two-Factor Authentication
│   │   ├── Admin
│   │   └── Audit
│   │
│   ├── tests/
│   ├── requirements.txt
│   ├── setup_env.py
│   └── .env
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── Dockerfile
└── README.md
```

---

## ⚠️ Known Limitations

- Database migrations are not implemented yet. Schema changes require manual database updates.
- Rate limiting is stored in memory, so it is not shared across multiple application instances.
- Rate limiting can be bypassed through forged proxy headers under the current proxy-trust configuration.
- Automated browser-based end-to-end tests are not implemented yet.

---

## 🔒 Security Highlights

SecureAuth implements several security practices:

- Argon2 for password hashing.
- Short-lived JWT access tokens.
- Rotating refresh tokens.
- HttpOnly cookies for refresh token storage.
- TOTP-based two-factor authentication.
- Recovery codes for account recovery.
- Account lockout after repeated failed login attempts.
- Role-based authorization.
- Session revocation and audit logging.
---
