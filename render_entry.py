"""Render entrypoint: restore the selected existing SQLite snapshot before app import."""
import base64
import gzip
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3

from starlette.requests import Request
from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse

gate_key = os.getenv("SALMAQ_ACCESS_KEY", "")
if len(gate_key) < 24:
    raise RuntimeError("A private access key (24+ characters) is required for the original database")

db = Path(os.getenv("SALMAQ_DB_PATH", "salmaq.db")).resolve()
snapshot = Path(os.getenv("SALMAQ_DB_B64_FILE", "/etc/secrets/salmaq-db.b64"))


def check_db(path):
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        if conn.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise RuntimeError("SQLite quick_check failed")
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("SQLite foreign key check failed")
    finally:
        conn.close()


if not db.exists():
    db.parent.mkdir(parents=True, exist_ok=True)
    tmp = db.with_name(f".restore-{secrets.token_hex(12)}.db")
    try:
        tmp.write_bytes(gzip.decompress(base64.b64decode(snapshot.read_text().strip(), validate=True)))
        check_db(tmp)
        os.replace(tmp, db)
    finally:
        tmp.unlink(missing_ok=True)
# Validate again after restart.
check_db(db)
os.environ["DATABASE_URL"] = "sqlite:///" + db.as_posix()
from main import app as salmaq_app

secure = bool(os.getenv("RENDER_EXTERNAL_HOSTNAME"))
cookie = "salmaq_preview_gate"
token = hmac.new(gate_key.encode(), b"salmaq-preview-access-v1", hashlib.sha256).hexdigest()
prompt = """<!doctype html><html lang="kk"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Salmaq</title><h1>Salmaq</h1><form method="post" action="/__render-access">
<label>Кіру коды <input name="code" type="password" required autofocus></label>
<button type="submit">Кіру</button></form></html>"""


async def app(scope, receive, send):
    if scope["type"] != "http":
        return await salmaq_app(scope, receive, send)
    path = scope["path"]
    if path == "/__health":
        return await PlainTextResponse("ok")(scope, receive, send)
    if gate_key:
        request = Request(scope, receive)
        if path == "/__render-access" and request.method == "POST":
            if request.headers.get("sec-fetch-site") == "cross-site":
                return await PlainTextResponse("Forbidden", status_code=403)(scope, receive, send)
            form = await request.form()
            code = form.get("code")
            if isinstance(code, str) and hmac.compare_digest(code.encode(), gate_key.encode()):
                response = RedirectResponse("/", status_code=303)
                response.set_cookie(cookie, token, secure=secure, httponly=True, samesite="strict", max_age=86400)
                response.headers["Cache-Control"] = "no-store"
                return await response(scope, receive, send)
        if not hmac.compare_digest(request.cookies.get(cookie, "").encode(), token.encode()):
            if request.method in {"GET", "HEAD"} and path in {
                "/", "/shop", "/static/style.css", "/static/app.js"
            }:
                # Public pages render as a guest, even if an application
                # session cookie or Authorization header is present.
                public_scope = dict(scope, headers=[
                    (k, v) for k, v in scope["headers"]
                    if k not in {b"cookie", b"authorization"}
                ])
                return await salmaq_app(public_scope, receive, send)
            response = HTMLResponse(prompt, status_code=401, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})
            return await response(scope, receive, send)
    await salmaq_app(scope, receive, send)
