"""
KeyPulse dashboard — view your typing stats in the browser.

Run:  python dashboard.py
Then open http://127.0.0.1:8723

Reads the same database the tracker writes to. Safe to run at the same
time as the tracker (SQLite is in WAL mode).
"""

from datetime import date, timedelta
from flask import Flask, jsonify, request, render_template_string

import db

app = Flask(__name__)

PAGE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KeyPulse</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
  :root { --bg:#0f1115; --panel:#171a21; --ink:#e7e9ee; --muted:#8b90a0;
          --accent:#5b8cff; --line:#262a34; }
  * { box-sizing:border-box; }
  body { margin:0; font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
         background:var(--bg); color:var(--ink); }
  header { padding:24px 28px 8px; }
  h1 { margin:0; font-size:20px; letter-spacing:.3px; }
  .sub { color:var(--muted); font-size:13px; margin-top:2px; }
  .total { color:var(--accent); font-weight:600; }
  .tabs { display:flex; gap:6px; padding:14px 28px 0; flex-wrap:wrap; }
  .tab { background:var(--panel); color:var(--muted); border:1px solid var(--line);
         padding:8px 16px; border-radius:999px; cursor:pointer; font-size:13px; }
  .tab.active { color:var(--ink); border-color:var(--accent); }
  .wrap { padding:18px 28px 40px; }
  .panel { background:var(--panel); border:1px solid var(--line);
           border-radius:14px; padding:18px; }
  .nav { display:flex; align-items:center; gap:10px; margin-bottom:12px; }
  .nav button { background:transparent; border:1px solid var(--line); color:var(--ink);
                border-radius:8px; padding:4px 10px; cursor:pointer; }
  .nav .label { color:var(--muted); font-size:13px; }
  canvas { max-height:420px; }
</style>
</head>
<body>
  <header>
    <h1>KeyPulse</h1>
    <div class="sub">Lifetime keystrokes: <span class="total" id="lifetime">—</span>
      &nbsp;·&nbsp; counts only, never records which keys</div>
  </header>

  <div class="tabs">
    <div class="tab active" data-view="hourly">Today (hourly)</div>
    <div class="tab" data-view="daily">Daily</div>
    <div class="tab" data-view="weekly">Weekly</div>
    <div class="tab" data-view="monthly">Monthly</div>
  </div>

  <div class="wrap">
    <div class="panel">
      <div class="nav" id="nav"></div>
      <canvas id="chart"></canvas>
    </div>
  </div>

<script>
const fmt = n => n.toLocaleString();
let view = "hourly";
let dayOffset = 0;   // for the hourly view: 0 = today, -1 = yesterday...
let chart;

async function getJSON(url){ const r = await fetch(url); return r.json(); }

function dayString(offset){
  const d = new Date(); d.setDate(d.getDate()+offset);
  // Use LOCAL date parts (not toISOString, which is UTC) so this matches
  // the tracker, which buckets keystrokes by local time.
  const y = d.getFullYear();
  const m = String(d.getMonth()+1).padStart(2,'0');
  const day = String(d.getDate()).padStart(2,'0');
  return `${y}-${m}-${day}`;
}

function render(labels, data, label, color){
  const ctx = document.getElementById('chart');
  if (chart) chart.destroy();
  chart = new Chart(ctx, {
    type:'bar',
    data:{ labels, datasets:[{ label, data, backgroundColor:color,
            borderRadius:6, maxBarThickness:46 }]},
    options:{ responsive:true, plugins:{ legend:{display:false},
      tooltip:{callbacks:{label:c=>fmt(c.parsed.y)+' keys'}}},
      scales:{ x:{ grid:{display:false}, ticks:{color:'#8b90a0'}},
               y:{ grid:{color:'#262a34'}, ticks:{color:'#8b90a0'},
                   beginAtZero:true }}}
  });
}

function setNav(html){ document.getElementById('nav').innerHTML = html; }

async function load(){
  if (view === "hourly"){
    const day = dayString(dayOffset);
    setNav(`<button onclick="step(-1)">‹</button>
            <span class="label">${day}</span>
            <button onclick="step(1)" ${dayOffset>=0?'disabled':''}>›</button>`);
    const rows = await getJSON('/api/hourly?day='+day);
    render(rows.map(r=>String(r.hour).padStart(2,'0')+':00'),
           rows.map(r=>r.count), 'Keys', '#5b8cff');
  } else if (view === "daily"){
    setNav(`<span class="label">Last 30 days</span>`);
    const rows = await getJSON('/api/daily?days=30');
    render(rows.map(r=>r.day.slice(5)), rows.map(r=>r.count), 'Keys', '#5b8cff');
  } else if (view === "weekly"){
    setNav(`<span class="label">Last 12 weeks (week starting…)</span>`);
    const rows = await getJSON('/api/weekly?weeks=12');
    render(rows.map(r=>r.label.slice(5)), rows.map(r=>r.count), 'Keys', '#48c78e');
  } else {
    setNav(`<span class="label">Last 12 months</span>`);
    const rows = await getJSON('/api/monthly?months=12');
    render(rows.map(r=>r.label), rows.map(r=>r.count), 'Keys', '#f0a04b');
  }
}

function step(delta){ dayOffset = Math.min(0, dayOffset+delta); load(); }

document.querySelectorAll('.tab').forEach(t=>{
  t.onclick = () => {
    document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));
    t.classList.add('active');
    view = t.dataset.view; dayOffset = 0; load();
  };
});

getJSON('/api/lifetime').then(d=>document.getElementById('lifetime').textContent=fmt(d.total));
load();
setInterval(()=>{ if(view==="hourly" && dayOffset===0) load(); }, 15000);
</script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(PAGE)


@app.route("/api/hourly")
def api_hourly():
    day = request.args.get("day", date.today().isoformat())
    return jsonify(db.hourly_for_day(day))


@app.route("/api/daily")
def api_daily():
    days = int(request.args.get("days", 30))
    end = date.today()
    start = end - timedelta(days=days - 1)
    return jsonify(db.daily_totals(start.isoformat(), end.isoformat()))


@app.route("/api/weekly")
def api_weekly():
    return jsonify(db.weekly_totals(int(request.args.get("weeks", 12))))


@app.route("/api/monthly")
def api_monthly():
    return jsonify(db.monthly_totals(int(request.args.get("months", 12))))


@app.route("/api/lifetime")
def api_lifetime():
    return jsonify({"total": db.lifetime_total()})


def run(host="127.0.0.1", port=8723):
    db.init_db()
    print(f"[keypulse] dashboard at http://{host}:{port}")
    app.run(host=host, port=port, threaded=True)


if __name__ == "__main__":
    run()