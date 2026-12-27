import html
import json
import os
import re
import urllib.request


def send_email(to: str, subject: str, body: str) -> None:
    key = os.getenv("BREVO_API_KEY")
    if not key:  # development: read the code in the backend terminal
        print(f"\n--- EMAIL to {to}: {subject} ---\n{body}\n", flush=True)
        return
    payload = {"sender": {"name": "SecureAuth", "email": os.environ["MAIL_FROM"]},
               "to": [{"email": to}], "subject": subject, "textContent": body}
    link = re.search(r"https?://\S+", body)
    if link:  # add a clickable button to the HTML version
        url = html.escape(link.group())
        text = html.escape(body[:link.start()]).replace("\n", "<br>")
        payload["htmlContent"] = (f'<p>{text}</p><p><a href="{url}" style="background:#4f46e5;'
                           'color:#fff;padding:12px 20px;border-radius:8px;'
                           'text-decoration:none">Continue</a></p>')
    request = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email", json.dumps(payload).encode(),
        {"api-key": key, "Content-Type": "application/json",
         "User-Agent": "secureauth/1.0"})
    urllib.request.urlopen(request, timeout=10).close()
