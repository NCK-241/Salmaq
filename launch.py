"""Open the local Salmaq site once the HTTP server is ready."""
import hashlib
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

URL = "http://127.0.0.1:8232/"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ready():
    try:
        with opener.open(URL, timeout=1) as response:
            return response.geturl() == URL and b"Salmaq</title>" in response.read(4096)
    except OSError:
        return False


def open_site():
    print("Salmaq:", URL, flush=True)
    if not webbrowser.open(URL, new=2):
        print("Open the address above in your browser.")


def wait_for_site():
    for _ in range(120):
        if ready():
            open_site()
            return
        time.sleep(0.25)
    print("Open manually when the server is ready:", URL)


def main():
    if ready():
        open_site()
        return
    requirements = Path("requirements.txt")
    marker = Path(sys.prefix) / ".salmaq-requirements"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != digest:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(requirements)], check=True)
        marker.write_text(digest)
    import uvicorn
    threading.Thread(target=wait_for_site, daemon=True).start()
    uvicorn.run("main:app", host="127.0.0.1", port=8232)


if __name__ == "__main__":
    main()
