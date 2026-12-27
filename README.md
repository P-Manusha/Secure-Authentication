# SecureAuth 🔐

A full-stack authentication and user management system built with **React, FastAPI, and PostgreSQL**, featuring modern security practices, multi-factor authentication, session management, and role-based access control.

**Live Demo:** [SecureAuth](https://secure-authentication-mqo3.onrender.com)

> **Note:** The live demo runs on Render's free plan. The first request after a period of inactivity may take some time to respond.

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

## 🚀 Run Locally

### Prerequisites

Make sure you have the following installed:

- Python 3.10+
- Node.js 20.19+ or 22.12+
- npm
- Git

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd SecureAuth
```

### 2. Backend Setup

Navigate to the backend directory:

```powershell
cd backend
```

Create a virtual environment:

```powershell
python -m venv .venv
```

Install dependencies:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Generate the environment configuration:

```powershell
.\.venv\Scripts\python setup_env.py
```

Start the FastAPI development server:

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

The backend will be available at:

`http://127.0.0.1:8000`

### 3. Frontend Setup

Open a **second terminal** in VS Code.

Navigate to the frontend directory:

```powershell
cd frontend
```

Install dependencies:

```powershell
npm install
```

Start the development server:

```powershell
npm run dev
```

The frontend will be available at:

`http://localhost:5173`

---

## 🔑 Environment Variables

The `setup_env.py` script creates `backend/.env` and generates the first two security keys.

| Variable | Description |
|---|---|
| `JWT_SECRET` | Secret key used to sign JWT tokens (minimum 32 characters). |
| `TOTP_KEY` | Fernet key used to encrypt 2FA secrets. |
| `DATABASE_URL` | PostgreSQL connection string. Leave unset to use SQLite locally. |
| `BREVO_API_KEY` | API key used to send emails through Brevo. |
| `MAIL_FROM` | Verified sender email address in Brevo. |
| `APP_URL` | Application URL used when generating email verification and password reset links. |
| `ADMIN_EMAIL` | Email address that receives admin privileges when the account logs in. |

> **Security Warning:** Never commit your `.env` file, API keys, database credentials, JWT secrets, or other sensitive information to GitHub.

Without a Brevo API key, email verification codes and links are printed in the backend terminal for local development.

---

## 🧪 Run Tests

Navigate to the backend directory:

```powershell
cd backend
```

Run the automated tests:

```powershell
.\.venv\Scripts\python -m pytest
```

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

## 👨‍💻 Author

Developed as a full-stack authentication and user management project.

**Project:** SecureAuth

**Live Demo:** https://secure-authentication-mqo3.onrender.com

---

⭐ If you find this project useful, consider giving the repository a star!
