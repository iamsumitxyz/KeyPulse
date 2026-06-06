# KeyPulse

A lightweight background **keystroke counter** with a local dashboard.
Shows keystrokes per hour (today), per day, per week, and per month.

> **Privacy / what this is NOT.** KeyPulse counts *how many* keys you press and
> *when*. It never records *which* keys — there is no place in the code or the
> database for key identity or text. It is a productivity meter (like WhatPulse),
> not a keylogger. All data stays local in `~/.keypulse/keypulse.db`; nothing is
> sent anywhere. **Only install it on machines whose owner knows it's there.**

---

## 1. Run & test on your laptop

```bash
cd keypulse
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Easiest: tracker + dashboard together, opens the browser for you
python app.py
# -> http://127.0.0.1:8723
```

Or run the two pieces separately (useful for the background-service setup below):

```bash
python tracker.py      # counts in the background, headless
python dashboard.py    # view charts whenever you want
```

**macOS note:** the first time you run the tracker, macOS will block the
keyboard listener until you grant permission in
*System Settings → Privacy & Security → Accessibility* (add Terminal, or the
built executable). This is required for any app that reads global key events.

The dashboard auto-refreshes today's hourly chart every 15 seconds. Tabs switch
between Today / Daily / Weekly / Monthly; the ‹ › arrows page back through days.

---

## 2. Run automatically in the background

You want **only `tracker.py`** auto-starting (the dashboard you open on demand).

### Linux (systemd user service)
`~/.config/systemd/user/keypulse.service`:
```ini
[Unit]
Description=KeyPulse keystroke counter
[Service]
ExecStart=%h/keypulse/.venv/bin/python %h/keypulse/tracker.py
Restart=on-failure
[Install]
WantedBy=default.target
```
```bash
systemctl --user daemon-reload
systemctl --user enable --now keypulse
loginctl enable-linger $USER     # keep running after logout
```

### macOS (launchd)
`~/Library/LaunchAgents/com.keypulse.tracker.plist` with a `ProgramArguments`
array pointing to your venv python + `tracker.py`, and `RunAtLoad = true`.
Then `launchctl load ~/Library/LaunchAgents/com.keypulse.tracker.plist`.
Grant Accessibility permission as above.

### Windows (Task Scheduler)
Create a task: *Trigger* = "At log on", *Action* = start
`.venv\Scripts\pythonw.exe` with argument `tracker.py`
(`pythonw` = no console window). Check "Run only when user is logged on".

---

## 3. Ship to teammates

### Option A — single executable (recommended)
[PyInstaller](https://pyinstaller.org) bundles Python + deps into one file.
Build the all-in-one `app.py` so they get tracker + dashboard in one click:

```bash
pip install pyinstaller
pyinstaller --onefile --name KeyPulse app.py
# result: dist/KeyPulse  (or dist/KeyPulse.exe on Windows)
```

Important: **build on each target OS** — a PyInstaller binary is not
cross-platform. Build the `.exe` on Windows, the macOS binary on a Mac, etc.
Teammates double-click it; it counts in the background and opens the dashboard.
On macOS they'll still grant Accessibility permission once.

To make the executable auto-start, point the service/Task Scheduler entries in
section 2 at the built binary instead of `python tracker.py`.

### Option B — Docker
A container is the **wrong tool for the tracker**: capturing global keystrokes
requires access to the host's input devices, which is isolated away inside a
container (and effectively impossible on Docker Desktop for Mac/Windows). Keep
the tracker native.

You *can* containerize the **dashboard** alone — mount the host DB read-only and
serve charts — but for a per-person desktop tool the single executable is
simpler. If you later centralize data (a team leaderboard), that's a server-side
service, not a host keyboard hook, and Docker fits fine there.

---

## Data & reset
- Database: `~/.keypulse/keypulse.db` (override with `KEYPULSE_DATA_DIR`).
- To reset stats: stop the tracker and delete that file.
- Schema is just `(day, hour, count)` — easy to export or pull into a
  central store later if you want team aggregates.

## Files
| file | role |
|---|---|
| `db.py` | SQLite storage + aggregation queries (counts only) |
| `tracker.py` | background counter (pynput listener → hourly buckets) |
| `dashboard.py` | Flask dashboard + JSON API |
| `app.py` | runs tracker + dashboard together (single-exe build) |

## Extending
- Add mouse-click counting: a `pynput.mouse.Listener` with the same flush pattern.
- Team leaderboard: have each client POST daily totals to a shared service
  (your MPS-style ingestion would handle this well); keep raw events local.
- Idle detection: skip flushes when no keys arrive, so AFK time reads as zero.
