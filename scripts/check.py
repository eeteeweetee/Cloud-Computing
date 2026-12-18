"""Create a sample record once, then read it back after each replacement."""
import json
import sys
import os
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

base, action, version = sys.argv[1:]
base = base.rstrip("/")
user = {"email": os.environ["CHECK_EMAIL"], "password": os.environ["CHECK_PASSWORD"]}


def call(path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = json.dumps(data).encode() if data else None
    with urlopen(Request(base + path, data=body, headers=headers), timeout=15) as response:
        return json.load(response)


health = call("/health")
print(health)
if health["version"] != version or health["status"] != "ok":
    raise SystemExit("Unexpected version or health response")
if action == "create":
    call("/auth/register", user)
token = call("/auth/login", user)["access_token"]
if action == "create":
    expiry = datetime.now(timezone.utc) + timedelta(days=7)
    post = call("/posts", {"title": "Storage check", "body": user["email"],
                           "topics": ["Tech"], "expires_at": expiry.isoformat()}, token)
    post_id = post["id"]
else:
    post_id = int(action)
saved = call(f"/posts/{post_id}", token=token)
if (saved["id"], saved["author"], saved["body"], saved["title"]) != (
        post_id, user["email"], user["email"], "Storage check"):
    raise SystemExit("The stored record did not match")
print("Verified post", saved["id"], saved["title"], saved["author"], saved["created_at"])
