"""python check_email.py you@gmail.com  (checks your Brevo settings)"""
import os
import sys
import urllib.error

from app.mailer import send_email

print("API key loaded:", bool(os.getenv("BREVO_API_KEY")))
print("MAIL_FROM:", os.getenv("MAIL_FROM"))
if not os.getenv("BREVO_API_KEY"):
    sys.exit("No key: add BREVO_API_KEY to backend/.env")
try:
    send_email(sys.argv[1], "SecureAuth test", "It works.")
    print("Accepted by Brevo. Check inbox, spam and Brevo's transactional logs.")
except urllib.error.HTTPError as error:
    print("Brevo refused:", error.code, error.read().decode())
