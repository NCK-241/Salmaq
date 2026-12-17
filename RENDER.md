Render startup
==============
Application root: repository root (branch render-private)
Build: pip install -r requirements.txt
Start: uvicorn render_entry:app --host 0.0.0.0 --port $PORT
Health check: /__health
Runtime: Python 3.14.3 (or compatible 3.14 patch)
Secret File: salmaq-db.b64 (gzip + Base64 SQLite; never commit)
Public preview: homepage and catalog are open. Users sign in normally for personal measurements and orders. Built-in demo accounts accept their existing local demo password. In the hosted site these accounts are read-only and can see generated examples and the public catalog, not real measurements or orders.
Optional: SALMAQ_JWT_SECRET (random string), SALMAQ_DB_PATH (/mounted/disk/salmaq.db for durable changes).
Without a disk, SQLite changes may be lost on instance replacement; the deployed snapshot still restores at startup.
