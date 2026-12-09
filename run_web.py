#!/usr/bin/env python3
"""Lance l'UI web Suivi gaz (dash).

Usage : python run_web.py            -> http://localhost:5000
        SUIVI_HOST=0.0.0.0 python run_web.py   (accès réseau/tablette)
        SUIVI_OPEN=1 python run_web.py         (ouvre le navigateur sur localhost)
"""
import os
import threading
import webbrowser

from web.app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("SUIVI_HOST", "localhost")
    port = int(os.environ.get("SUIVI_PORT", "5000"))
    url = f"http://localhost:{port}"
    print(f"\n  Suivi gaz -> ouvrez {url}\n")
    if os.environ.get("SUIVI_OPEN") == "1" and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host=host, port=port, debug=True)
