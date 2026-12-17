"""Render entrypoint: restore the selected existing SQLite snapshot before app import."""
import base64
import gzip
import os
from pathlib import Path
import secrets
import sqlite3

from starlette.responses import PlainTextResponse, RedirectResponse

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
os.environ["SALMAQ_HOSTED"] = "1"
from main import app as salmaq_app


async def app(scope, receive, send):
    if scope["type"] == "http":
        path = scope["path"]
        if path == "/__health":
            return await PlainTextResponse("ok")(scope, receive, send)
        if path == "/__render-access":
            return await RedirectResponse("/login", status_code=303, headers={"Cache-Control": "no-store"})(scope, receive, send)
    await salmaq_app(scope, receive, send)
