"""
KeyPulse background server — the headless, always-on entry point.

Like app.py (tracker + dashboard together) but built for running as a
service: it does NOT pop open a browser, and it redirects stdout/stderr to
a log file so a windowless process (pythonw under Task Scheduler) still
leaves something you can read.

Point your Windows Scheduled Task / launchd / systemd unit at THIS file.
Open the dashboard yourself at http://127.0.0.1:8723 whenever you want.
"""

import os
import sys
import threading

import db

LOG_PATH = os.path.join(db.DATA_DIR, "keypulse.log")


def _redirect_output():
    os.makedirs(db.DATA_DIR, exist_ok=True)
    # line-buffered append; a windowless service has no console to print to
    f = open(LOG_PATH, "a", buffering=1, encoding="utf-8")
    sys.stdout = f
    sys.stderr = f


def main():
    _redirect_output()
    db.init_db()

    import tracker
    import dashboard

    # Counter runs in the background; Flask owns the main thread and keeps
    # the process alive for as long as the service is running.
    threading.Thread(target=tracker.run, daemon=True).start()
    dashboard.run()


if __name__ == "__main__":
    main()
