Render startup
==============
Application root: repository root (branch render-private)
Build: pip install -r requirements.txt
Start: uvicorn render_entry:app --host 0.0.0.0 --port $PORT
Health check: /__health
Runtime: Python 3.14.3 (or compatible 3.14 patch)
Secret File: salmaq-db.b64 (gzip + Base64 SQLite; never commit)
Private preview: set SALMAQ_ACCESS_KEY to 24+ randomly generated characters. The homepage, catalog, and their assets are public read-only; accounts, health measurements, orders, and API remain behind the preview gate and normal application permissions. Original app credentials do not change.
Optional: SALMAQ_JWT_SECRET (random string), SALMAQ_DB_PATH (/mounted/disk/salmaq.db for durable changes).
Without a disk, SQLite changes may be lost on instance replacement; the deployed snapshot still restores at startup.
