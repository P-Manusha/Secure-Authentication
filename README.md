# SecureAuth: steps 1-3

Run in PowerShell from the project folder. Use two terminals.

## Backend
    cd backend
    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    $env:JWT_SECRET = .\.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
    .\.venv\Scripts\python -m uvicorn app.main:app --reload

Tests: `.\.venv\Scripts\python -m pytest`

Email codes print in the backend terminal unless SMTP_HOST is set.
In production (HTTPS) set COOKIE_SECURE=1.

## Frontend
    cd frontend
    npm.cmd install
    npm.cmd run dev

Open http://localhost:5173
