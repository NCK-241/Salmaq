"""Per-login shop sandbox. No private profiles or orders are copied."""
import re
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import time

from fastapi import HTTPException
from sqlalchemy import URL, create_engine, event, select
from sqlalchemy.pool import NullPool

from db import Cart, Category, Order, Product, User, foreign_keys

_root = TemporaryDirectory(prefix="salmaq-catalog-")
_stores = {}
_lock = Lock()
_CATALOG = (Category.__table__, Product.__table__)
_TABLES = (User.__table__, *_CATALOG, Cart.__table__, Order.__table__)


def bind_demo_catalog(s, claims, user_id):
    jti, expires = claims["jti"], claims["exp"]
    if not isinstance(jti, str) or not re.fullmatch(r"[0-9a-f]{32}", jti):
        raise HTTPException(401, "Sign in again")
    with _lock:
        now = time()
        for k, (until, engine, path) in list(_stores.items()):
            if until < now - 60:
                engine.dispose()
                path.unlink(missing_ok=True)
                del _stores[k]
        found = _stores.get(jti)
        if found is None:
            if len(_stores) >= 64:
                raise HTTPException(503, "All demo workspaces are in use. Try again later.")
            path = Path(_root.name) / (secrets.token_hex(16) + ".db")
            engine = create_engine(URL.create("sqlite", database=str(path)), poolclass=NullPool)
            event.listen(engine, "connect", foreign_keys)
            try:
                for table in _TABLES:
                    table.create(engine)
                with engine.begin() as conn:
                    # Only this synthetic owner row is needed for SQLite FKs.
                    conn.execute(User.__table__.insert().values(
                        id=user_id, login="sandbox", password="disabled",
                        name="Demo", age=26, height=172, admin=0))
                    for table in _CATALOG:
                        rows = [dict(row) for row in s.execute(select(table)).mappings()]
                        if rows:
                            conn.execute(table.insert(), rows)
            except Exception:
                engine.dispose()
                path.unlink(missing_ok=True)
                raise
            _stores[jti] = (expires, engine, path)
        else:
            _, engine, _ = found
    s.bind_mapper(Category, engine)
    s.bind_mapper(Product, engine)
    s.bind_mapper(Cart, engine)
    s.bind_mapper(Order, engine)
