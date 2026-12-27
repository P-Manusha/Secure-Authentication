"""Creates backend/.env once with permanent local secrets."""
import secrets
from pathlib import Path

from cryptography.fernet import Fernet

path = Path(".env")
if path.exists():
    print(".env already exists, left unchanged")
else:
    path.write_text(f"JWT_SECRET={secrets.token_hex(32)}\n"
                    f"TOTP_KEY={Fernet.generate_key().decode()}\n")
    print("Created .env")
