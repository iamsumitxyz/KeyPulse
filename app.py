"""
KeyPulse all-in-one — runs the tracker AND the dashboard in one process.
This is the convenient build for teammates: one executable, it counts in
the background and serves the dashboard locally.

Run:  python app.py            (then open http://127.0.0.1:8723)
"""

import threading
import webbrowser

import db
import tracker
import dashboard


def main():
    db.init_db()

    # Tracker runs in a background thread; dashboard owns the main thread.
    t = threading.Thread(target=tracker.run, daemon=True)
    t.start()

    # Open the browser shortly after the server comes up.
    threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:8723")).start()

    dashboard.run()


if __name__ == "__main__":
    main()
