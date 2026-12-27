SecureAuth

A full-stack authentication and user management system.

Live demo: https://secure-authentication-mqo3.onrender.com 

Features
Registration with email verification (8-digit code or link)
Password reset by email
Argon2 password hashing and password rules
15-minute JWT access tokens with rotating refresh tokens in HttpOnly cookies
Two-factor authentication with an authenticator app and recovery codes
Account lockout after 5 failed logins, plus rate limiting on sign-up and login
Active sessions: revoke one device or all of them
Login history, security alerts and audit logs
Roles: user, manager (view users) and admin (manage roles, account status and audit logs)
Responsive interface
Tech stack
Layer	Technology
Frontend	React, Vite
Backend	Python, FastAPI, SQLAlchemy
Database	PostgreSQL (live), SQLite (local)
Email	Brevo API
Deployment	Docker on Render, database on Neon

Environment variables

Name	Purpose
JWT_SECRET	Signs tokens 
TOTP_KEY	Encrypts 2FA secrets 
DATABASE_URL	PostgreSQL connection string
BREVO_API_KEY	Sends real email
MAIL_FROM	Sender address verified in Brevo
APP_URL	Site address used in email links
ADMIN_EMAIL	This account becomes admin when it logs in
Tests
powershell
cd backend
.\.venv\Scripts\python -m pytest
Project structure
backend/app/    API: authentication, sessions, 2FA, admin, audit
backend/tests/  automated tests
frontend/src/   React interface
Dockerfile      builds the frontend and serves it with the API
Known limitations
No database migrations yet, so table changes need manual work.
Rate limiting is held in memory and can be bypassed with forged proxy headers.
No automated browser tests.
