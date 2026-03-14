#!/usr/bin/env python3
"""
Math Drill - Hot Reload Dev Server

Usage:
    python3 server.py

Opens http://localhost:8080 and watches index.html for changes.
When you update the file (e.g. via Claude), the browser auto-reloads.
"""

import http.server
import json
import os
import threading
import time
import socketserver
from pathlib import Path

PORT = 8080
WATCH_FILE = Path(__file__).parent / "index.html"

# Track file modification time
last_mtime = WATCH_FILE.stat().st_mtime if WATCH_FILE.exists() else 0
reload_flag = threading.Event()


def watch_file():
    """Watch index.html for changes and set reload flag."""
    global last_mtime
    while True:
        try:
            mtime = WATCH_FILE.stat().st_mtime
            if mtime != last_mtime:
                last_mtime = mtime
                reload_flag.set()
                print(f"[{time.strftime('%H:%M:%S')}] Change detected → reloading browsers")
        except FileNotFoundError:
            pass
        time.sleep(0.5)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WATCH_FILE.parent), **kwargs)

    def do_GET(self):
        if self.path == "/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            try:
                while True:
                    if reload_flag.wait(timeout=1):
                        reload_flag.clear()
                        self.wfile.write(b"data: reload\n\n")
                        self.wfile.flush()
                    else:
                        # Keepalive
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        return super().do_GET()

    def log_message(self, format, *args):
        if "/events" not in str(args):
            super().log_message(format, *args)


class ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    # Start file watcher
    watcher = threading.Thread(target=watch_file, daemon=True)
    watcher.start()

    server = ThreadedServer(("", PORT), Handler)
    print(f"""
╔══════════════════════════════════════════╗
║       ⚡ Math Drill Dev Server ⚡        ║
╠══════════════════════════════════════════╣
║                                          ║
║   → http://localhost:{PORT}               ║
║                                          ║
║   Watching: index.html                   ║
║   Auto-reload: enabled                   ║
║                                          ║
║   Edit index.html → browser reloads      ║
║   Ctrl+C to stop                         ║
║                                          ║
╚══════════════════════════════════════════╝
""")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.shutdown()
