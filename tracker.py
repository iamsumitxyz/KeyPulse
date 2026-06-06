"""
KeyPulse tracker — counts keystrokes in the background.

PRIVACY: This listens for key-press *events* and increments a counter.
It does NOT read, store, or transmit which key was pressed. The callback
below intentionally ignores the `key` argument entirely.

Run headless:  python tracker.py
Stop:          Ctrl-C (or kill the process / stop the service)
"""

import time
import signal
import threading

from pynput import keyboard

import db

FLUSH_INTERVAL_SEC = 5  # how often the in-memory counter is written to disk

_lock = threading.Lock()
_pending = 0          # keystrokes counted since last flush
_stop = threading.Event()


def _on_press(key):
    # We do not look at `key`. We only count that *a* key was pressed.
    global _pending
    with _lock:
        _pending += 1


def _flusher():
    """Periodically write the buffered count into the current hour bucket."""
    global _pending
    while not _stop.is_set():
        _stop.wait(FLUSH_INTERVAL_SEC)
        with _lock:
            n, _pending = _pending, 0
        if n:
            try:
                db.add_count(n)
            except Exception as e:  # never let a write error kill the listener
                print(f"[keypulse] flush error: {e}")


def run():
    db.init_db()
    print(f"[keypulse] tracking started. Data: {db.DB_PATH}")
    print("[keypulse] counting keystrokes only — never recording which keys.")

    t = threading.Thread(target=_flusher, daemon=True)
    t.start()

    listener = keyboard.Listener(on_press=_on_press)
    listener.start()

    def _shutdown(*_):
        _stop.set()
        listener.stop()

    # signal.signal() only works on the main thread. When tracker.run() is
    # launched as a background thread (app.py / serve.py) we skip it; the
    # service manager handles stopping the process instead.
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)

    listener.join()
    _stop.set()
    # final flush
    with _lock:
        n = _pending
    if n:
        db.add_count(n)
    print("[keypulse] tracking stopped.")


if __name__ == "__main__":
    run()