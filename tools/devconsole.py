"""The dev console: one browser page to play a game on a desk PC and watch everything it does.

tools/pfview.py serves it (http://localhost:8052) and tools/dev.py starts the lot:

    python tools/dev.py jetsons

The page has the live playfield drawing (click a switch to close it), a button
for every switch, the same keys the display window uses (machines/<game>/gmc.cfg),
and live panels: every MPF event as it is posted, the modes running, the
current player's values and the machine's values. A box posts any event by
name. Nothing here is in the game: it listens on MPF's display link (BCP) and
closes switches through it, exactly as the display does.
"""
import collections
import configparser
import json
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEPT = 3000                     # log lines kept for the page


class Log:
    """What the game has said, for the page: events, switches, modes and values, newest last."""

    def __init__(self):
        self.lines = collections.deque(maxlen=KEPT)
        self.count = 0
        self.began = time.monotonic()
        self.modes = []             # [name, priority], as MPF last listed them
        self.players = {}           # player number: {name: value}
        self.player = 1
        self.machine = {}
        self.send = None            # set while the game is connected: send(command, **params)

    def add(self, kind, name, detail=""):
        self.count += 1
        self.lines.append([self.count, round(time.monotonic() - self.began, 2), kind, name, detail])

    def since(self, n):
        return [line for line in self.lines if line[0] > n]


def short(value, most=160):
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= most else text[:most - 1] + "…"


def heard(log, command, params):
    """One message from MPF: keep what the page shows. Returns True if it was one of ours."""
    if command == "monitored_event":
        name = params.get("event_name", "")
        args = params.get("args") or params.get("event_kwargs") or {}
        if isinstance(args, dict):
            args = {k: v for k, v in args.items() if k not in ("priority",)}
        log.add("event", name, short(args) if args else "")
    elif command == "mode_list":
        log.modes = params.get("running_modes") or []
    elif command == "mode_start":
        log.add("mode", params.get("name", ""), "started, priority %s" % params.get("priority", ""))
    elif command == "mode_stop":
        log.add("mode", params.get("name", ""), "stopped")
    elif command == "player_variable":
        number = int(params.get("player_num", 1) or 1)
        log.players.setdefault(number, {})[params.get("name", "")] = params.get("value")
        log.add("player", "P%d %s" % (number, params.get("name", "")), short(params.get("value")))
    elif command == "player_turn_start":
        log.player = int(params.get("player_num", 1) or 1)
    elif command == "machine_variable":
        log.machine[params.get("name", "")] = params.get("value")
        log.add("machine", params.get("name", ""), short(params.get("value")))
    else:
        return False
    return True


def keys(game):
    """The display's keys, so this page uses the same ones: {key: [switch, held]}."""
    parser = configparser.ConfigParser()
    parser.optionxform = str
    path = ROOT / "machines" / game / "gmc.cfg"
    out = {}
    if path.exists():
        parser.read(path, encoding="utf-8")
        if parser.has_section("keyboard"):
            for key, value in parser.items("keyboard"):
                try:
                    spec = json.loads(value)
                except ValueError:
                    continue
                if len(spec) >= 2 and spec[0] == "switch":
                    out[key] = [spec[1], len(spec) > 2 and spec[2] == "active"]
    return out


def layout(field, game):
    """What the page needs once: every switch with its place and kind, and the keys."""
    switches = []
    for name, spot in (field.map.get("switches") or {}).items():
        switches.append({"name": name, "at": spot["at"], "by": spot.get("by", ""), "holds": bool(spot.get("holds"))})
    drawn = {s["name"] for s in switches}
    board = keys(game)
    for key, (name, held) in board.items():            # cabinet buttons and the like: not on the drawing
        if name not in drawn:
            drawn.add(name)
            switches.append({"name": name, "at": None, "by": "cabinet", "holds": False})
    return {"game": game, "switches": switches, "keys": board}


def state(field, since):
    log = field.log
    return {"lines": log.since(since), "count": log.count, "modes": log.modes, "player": log.player,
            "values": log.players.get(log.player, {}), "machine": log.machine,
            "on": sorted(name for name, on in field.switches.items() if on), "note": field.note,
            "connected": log.send is not None}


def act(field, what, query):
    """Something the page asked for. Returns a short answer."""
    log = field.log
    if log.send is None:
        return {"ok": False, "why": "the game is not connected"}
    name = (query.get("name") or [""])[0]
    if what == "switch":
        how = (query.get("state") or ["hit"])[0]
        if how == "hit":
            log.send("switch", name=name, state=1)
            field.loop.call_later(0.12, lambda: log.send and log.send("switch", name=name, state=0))
        else:
            log.send("switch", name=name, state=1 if how == "on" else 0)
    elif what == "event":
        log.send("trigger", name=name)
        log.add("sent", name, "posted from the console")
    elif what == "drain":
        empty = [n for n, spot in (field.map.get("switches") or {}).items()
                 if spot.get("by") == "drain" and not field.switches.get(n, 0)]
        if not empty:
            return {"ok": False, "why": "every ball is home already"}
        log.send("switch", name=empty[0], state=1)
    else:
        return {"ok": False, "why": "unknown"}
    return {"ok": True}


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Dev console</title>
<style>
* { box-sizing: border-box; }
body { margin:0; background:#060a1c; color:#fff7d6; font:13px/1.35 "Segoe UI", system-ui, sans-serif; height:100vh; display:flex; overflow:hidden; }
#field { height:100vh; flex:none; position:relative; }
#field img { height:100vh; display:block; cursor:crosshair; }
#mid { width:300px; flex:none; overflow:auto; padding:10px; border-left:1px solid #1c2c66; border-right:1px solid #1c2c66; }
#right { flex:1; min-width:0; display:flex; flex-direction:column; }
h2 { font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:#73e6eb; margin:12px 0 6px; }
h2:first-child { margin-top:0; }
button { background:#13235c; color:#fff7d6; border:1px solid #2a3f86; border-radius:6px; padding:5px 8px; margin:2px; cursor:pointer; font:inherit; }
button:hover { border-color:#73e6eb; } button.on { background:#ffdb4d; color:#0d1a45; border-color:#ffdb4d; }
button.big { padding:8px 12px; font-weight:600; } button kbd { opacity:.6; font:11px Consolas, monospace; margin-left:5px; }
input { background:#0d1a45; color:#fff7d6; border:1px solid #2a3f86; border-radius:6px; padding:5px 8px; font:inherit; }
#status { padding:6px 10px; background:#0d1a45; border-bottom:1px solid #1c2c66; display:flex; gap:14px; align-items:center; }
#status b { color:#ffdb4d; } .dot { width:9px; height:9px; border-radius:50%; display:inline-block; background:#f2615a; margin-right:5px; } .dot.up { background:#5ee08a; }
#tabs { display:flex; gap:2px; padding:6px 10px 0; } #tabs button { border-radius:6px 6px 0 0; margin:0; } #tabs button.on { background:#2fb7ac; border-color:#2fb7ac; }
#bar { padding:6px 10px; display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.pane { flex:1; overflow:auto; padding:0 10px 10px; display:none; font:12px/1.5 Consolas, "Cascadia Mono", monospace; } .pane.on { display:block; }
.line { white-space:nowrap; } .line .t { color:#5c6fa8; } .line .k { display:inline-block; width:62px; }
.event .k { color:#73e6eb; } .switch .k { color:#ffdb4d; } .mode .k { color:#ff9433; } .player .k { color:#c79bff; } .machine .k { color:#8fb4ff; } .sent .k { color:#5ee08a; }
.line .d { color:#b9c6e8; } table { border-collapse:collapse; width:100%; } td { padding:2px 8px 2px 0; vertical-align:top; border-bottom:1px solid #131f4c; }
td.v { color:#ffdb4d; word-break:break-all; } tr.fresh td { background:#1c2c66; }
small { color:#7d8fc4; }
</style></head><body>
<div id="field"><img id="pf" src="/stream" alt="playfield"></div>
<div id="mid"></div>
<div id="right">
  <div id="status"><span><span class="dot" id="dot"></span><span id="link">waiting for the game</span></span><span id="note"></span><span id="score"></span></div>
  <div id="tabs"></div>
  <div id="bar">
    <input id="filter" placeholder="show only lines with…" size="26">
    <label><input type="checkbox" id="quiet" checked> hide timer and switch chatter</label>
    <label><input type="checkbox" id="follow" checked> follow</label>
    <button id="clear">Clear</button>
    <span style="flex:1"></span>
    <input id="post" placeholder="post an event by name" size="26"><button id="send">Post</button>
  </div>
  <div class="pane on" id="log"></div>
  <div class="pane" id="modes"></div>
  <div class="pane" id="values"></div>
  <div class="pane" id="machine"></div>
</div>
<script>
const $ = id => document.getElementById(id);
const get = (path) => fetch(path).then(r => r.json()).catch(() => ({}));
let layout = {switches: [], keys: {}}, seen = 0, held = {}, last = {}, lastM = {};
const NOISY = /^(timer_|sw_|s_.*_(active|inactive)$|.*_tick$|balldevice_.*_(ok_to_receive|ball_count_changed)|flipper_|.*_hit$|machine_var_|player_(score|[a-z_]+)$|bcp_)/;
const tabs = {log: "Events", modes: "Modes", values: "Player", machine: "Machine"};
for (const [id, name] of Object.entries(tabs)) {
  const b = document.createElement("button"); b.textContent = name; b.dataset.id = id; if (id === "log") b.className = "on";
  b.onclick = () => { document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id === id)); document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("on", x === b)); };
  $("tabs").appendChild(b);
}
const sw = (name, state) => get(`/do/switch?name=${encodeURIComponent(name)}&state=${state}`);
function keyOf(name) { for (const [k, v] of Object.entries(layout.keys)) if (v[0] === name) return k; return ""; }
function pretty(name) { return name.replace(/^s_/, "").replace(/_/g, " "); }
function build() {
  const groups = [["Cabinet", s => s.by === "cabinet"], ["Shots", s => ["left", "right"].includes(s.by) && !/target|extra/.test(s.name)],
    ["Targets", s => /target|extra/.test(s.name)], ["Lanes and rollovers", s => ["fall", "pass"].includes(s.by)],
    ["Bumpers and slings", s => s.by === "bounce"], ["Ball", s => ["drain", "lane"].includes(s.by)]];
  const mid = $("mid"); mid.innerHTML = "";
  const top = document.createElement("div");
  top.innerHTML = '<h2>Ball</h2><button class="big" id="drain">Drain a ball</button><div><small>Click the playfield to close the nearest switch. Keys are the same as the display window\'s.</small></div>';
  mid.appendChild(top); $("drain").onclick = () => get("/do/drain");
  for (const [title, pick] of groups) {
    const list = layout.switches.filter(pick); if (!list.length) continue;
    const h = document.createElement("h2"); h.textContent = title; mid.appendChild(h);
    for (const s of list) {
      const b = document.createElement("button"); b.dataset.sw = s.name;
      const k = keyOf(s.name); b.innerHTML = pretty(s.name) + (k ? `<kbd>${k}</kbd>` : "");
      const holdable = /flipper/.test(s.name);
      if (holdable) { b.onmousedown = () => sw(s.name, "on"); b.onmouseup = b.onmouseleave = () => sw(s.name, "off"); }
      else b.onclick = () => sw(s.name, s.holds || s.by === "drain" ? "on" : "hit");
      mid.appendChild(b);
    }
  }
}
$("pf").onclick = e => {
  const r = e.target.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width * 540 - 20) / 500 * 100, y = ((e.clientY - r.top) / r.height * 1080 - 20) / 1040 * 200;
  let best = null, gap = 6;
  for (const s of layout.switches) { if (!s.at) continue; const d = Math.hypot(s.at[0] - x, s.at[1] - y); if (d < gap) { gap = d; best = s; } }
  if (best) sw(best.name, best.holds || best.by === "drain" ? "on" : "hit");
};
const CODES = {Slash: "SLASH", Space: "SPACE", Period: "PERIOD", Comma: "COMMA"};
function keyName(e) { if (CODES[e.code]) return CODES[e.code]; if (/^Key[A-Z]$/.test(e.code)) return e.code.slice(3); if (/^Digit\d$/.test(e.code)) return e.code.slice(5); if (/^F\d+$/.test(e.code)) return e.code; return ""; }
addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT" || e.repeat) return;
  const k = layout.keys[keyName(e)]; if (!k) return; e.preventDefault();
  held[e.code] = k[0]; sw(k[0], "on");
});
addEventListener("keyup", e => { const name = held[e.code]; if (!name) return; delete held[e.code]; const k = layout.keys[keyName(e)]; if (!(k && k[1])) sw(name, "off"); });
$("send").onclick = () => { const v = $("post").value.trim(); if (v) get("/do/event?name=" + encodeURIComponent(v)); };
$("post").onkeydown = e => { if (e.key === "Enter") $("send").onclick(); };
$("clear").onclick = () => { $("log").innerHTML = ""; };
$("filter").oninput = () => { const f = $("filter").value.toLowerCase(); document.querySelectorAll("#log .line").forEach(l => l.style.display = !f || l.textContent.toLowerCase().includes(f) ? "" : "none"); };
function esc(s) { return String(s).replace(/[&<>]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c])); }
function table(el, values, before) {
  const names = Object.keys(values).sort();
  el.innerHTML = "<table>" + names.map(n => { const v = typeof values[n] === "string" ? values[n] : JSON.stringify(values[n]);
    return `<tr class="${before[n] !== undefined && before[n] !== v ? "fresh" : ""}"><td>${esc(n)}</td><td class="v">${esc(v)}</td></tr>`; }).join("") + "</table>";
  for (const n of names) before[n] = typeof values[n] === "string" ? values[n] : JSON.stringify(values[n]);
}
async function tick() {
  const s = await get("/state?since=" + seen);
  if (s.count !== undefined) {
    if (s.count < seen) { seen = 0; }
    $("dot").className = "dot" + (s.connected ? " up" : ""); $("link").textContent = s.connected ? "game connected" : "waiting for the game";
    $("note").innerHTML = "<b>" + esc(s.note || "") + "</b>";
    $("score").textContent = s.values && s.values.score !== undefined ? "score " + Number(s.values.score).toLocaleString() : "";
    const log = $("log"), f = $("filter").value.toLowerCase(), quiet = $("quiet").checked, frag = document.createDocumentFragment();
    for (const [n, t, kind, name, detail] of s.lines || []) {
      seen = Math.max(seen, n);
      if (quiet && kind === "event" && NOISY.test(name)) continue;
      if (quiet && kind === "player" && /(_time|score)$/.test(name)) continue;
      const d = document.createElement("div"); d.className = "line " + kind;
      d.innerHTML = `<span class="t">${t.toFixed(2).padStart(8)}</span> <span class="k">${kind}</span> ${esc(name)} <span class="d">${esc(detail)}</span>`;
      if (f && !d.textContent.toLowerCase().includes(f)) d.style.display = "none";
      frag.appendChild(d);
    }
    log.appendChild(frag);
    while (log.childElementCount > 1500) log.removeChild(log.firstChild);
    if ($("follow").checked) log.scrollTop = log.scrollHeight;
    $("modes").innerHTML = "<table>" + (s.modes || []).slice().sort((a, b) => b[1] - a[1]).map(m => `<tr><td>${esc(m[0])}</td><td class="v">priority ${m[1]}</td></tr>`).join("") + "</table>";
    table($("values"), s.values || {}, last); table($("machine"), s.machine || {}, lastM);
    const on = new Set(s.on || []);
    document.querySelectorAll("button[data-sw]").forEach(b => b.classList.toggle("on", on.has(b.dataset.sw)));
  }
  setTimeout(tick, 200);
}
get("/layout").then(l => { layout = l; document.title = "Dev console: " + l.game; build(); tick(); });
</script></body></html>
"""
