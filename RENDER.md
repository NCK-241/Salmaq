Render startup
==============
Application root: repository root (branch render-private)
Build: pip install -r requirements.txt
Start: uvicorn render_entry:app --host 0.0.0.0 --port $PORT
Health check: /__health
Runtime: Python 3.14.3 (or compatible 3.14 patch)
Secret File: salmaq-db.b64 (gzip + Base64 SQLite; never commit)
Public preview: homepage and catalog are open. Users sign in normally for personal measurements and orders. Built-in demo accounts accept their existing local demo password. Hosted demo accounts can try the cart and no-payment checkout in an isolated session. Their personal health pages remain read-only. The hosted demo administrator can edit a separate copy of the public catalog for each login and browse synthetic profile examples; private records are not copied. Demo catalog changes expire with the session and do not affect the site for anyone else.
Optional: SALMAQ_JWT_SECRET (random string), SALMAQ_DB_PATH (/mounted/disk/salmaq.db for durable changes).
Without a disk, SQLite changes may be lost on instance replacement; the deployed snapshot still restores at startup.
