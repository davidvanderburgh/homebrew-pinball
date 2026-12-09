"""The dev console: one browser page to play a game on a desk PC and watch everything it does.

tools/pfview.py serves it (http://localhost:8052) and tools/dev.py starts the lot:

    python tools/dev.py jetsons

The page is styled as the Spike 2 emulator's virtual playfield and uses its
keys. It has the live playfield drawing (click a switch to close it), a row
for every switch with its key (machines/<game>/gmc.cfg, shared with the display window),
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
    return {"game": game, "title": "The %s: dev console" % game.title(), "switches": switches, "keys": board}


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
<link rel="icon" href="/favicon.ico">
<style>
/* The Spike 2 emulator's virtual playfield design: its dark tokens, IBM Plex, one amber accent. */
@font-face { font-family: "IBM Plex Sans"; font-weight: 400; font-display: swap; src: local("IBM Plex Sans"), url(/fonts/ibm-plex-sans-latin-400-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Sans"; font-weight: 600; font-display: swap; src: local("IBM Plex Sans SemiBold"), url(/fonts/ibm-plex-sans-latin-600-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Sans Condensed"; font-weight: 600; font-display: swap; src: local("IBM Plex Sans Condensed SemiBold"), url(/fonts/ibm-plex-sans-condensed-latin-600-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Mono"; font-weight: 400; font-display: swap; src: local("IBM Plex Mono"), url(/fonts/ibm-plex-mono-latin-400-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Mono"; font-weight: 500; font-display: swap; src: local("IBM Plex Mono Medium"), url(/fonts/ibm-plex-mono-latin-500-normal.woff2) format("woff2"); }
:root {
  color-scheme: dark;
  --bg: #15171a; --bg-2: #1b1e22; --panel: #22262b; --panel-2: #2a2f35; --panel-3: #323841;
  --line: #333940; --line-2: #414951; --ink: #e9eae7; --ink-2: #b7bbb9; --ink-3: #8b9196;
  --accent: #e8a33d; --accent-ink: #1b1d1f; --accent-soft: rgba(232,163,61,.14);
  --ok: #6fc07a; --err: #f0705f; --info: #7fb0e6; --key: #7ecbff; --field: #101010;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
  --sans: "IBM Plex Sans", system-ui, "Segoe UI", sans-serif;
  --cond: "IBM Plex Sans Condensed", "IBM Plex Sans", system-ui, sans-serif;
}
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; background: var(--bg); color: var(--ink); }
body { font-family: var(--sans); font-size: 13px; line-height: 1.4; overflow: hidden; -webkit-font-smoothing: antialiased; }
#app { height: 100%; display: flex; flex-direction: column; border-top: 4px solid var(--accent); }
::-webkit-scrollbar { width: 11px; height: 11px; }
::-webkit-scrollbar-thumb { background: var(--line-2); border-radius: 8px; border: 3px solid transparent; background-clip: padding-box; }
.eyebrow { font-family: var(--cond); text-transform: uppercase; letter-spacing: .08em; font-size: 11px; color: var(--ink-3); font-weight: 600; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 28px; padding: 0 12px; border-radius: 6px; border: 1px solid var(--line-2); background: var(--panel-2); color: var(--ink); font-family: var(--cond); font-weight: 600; font-size: 13px; letter-spacing: .01em; cursor: pointer; white-space: nowrap; }
.btn:hover { background: var(--panel-3); border-color: var(--ink-3); } .btn:active { transform: translateY(1px); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.btn.sm { height: 24px; padding: 0 9px; font-size: 12px; }
input[type=text] { height: 28px; border-radius: 6px; border: 1px solid var(--line-2); background: var(--panel); color: var(--ink); font: 12.5px var(--mono); padding: 0 8px; }
input[type=checkbox] { accent-color: var(--accent); margin: 0 4px 0 0; }
label { display: inline-flex; align-items: center; font-size: 12px; color: var(--ink-2); cursor: pointer; }

.pf-body { flex: 1 1 auto; display: flex; min-height: 0; }
.pf-main { flex: 0 0 auto; display: flex; flex-direction: column; min-height: 0; background: var(--bg); }
.pf-stagewrap { flex: 1 1 auto; min-height: 0; display: flex; align-items: center; justify-content: center; padding: 8px; }
.pf-stage { height: 100%; background: var(--field); border-radius: 4px; box-shadow: 0 0 0 1px var(--line), 0 10px 30px rgba(0,0,0,.4); overflow: hidden; }
.pf-stage img { height: 100%; display: block; cursor: crosshair; user-select: none; -webkit-user-drag: none; }
.pf-status { flex: 0 0 auto; display: flex; align-items: center; gap: 10px; min-height: 36px; padding: 4px 10px 4px 12px; border-top: 1px solid var(--line); background: var(--bg-2); }
.pf-status .sp { flex: 1 1 0; }
.pf-rig { display: inline-flex; align-items: center; gap: 6px; height: 22px; padding: 0 9px; border-radius: 11px; background: var(--accent); color: #111; font: 600 12px var(--cond); letter-spacing: .02em; white-space: nowrap; }
.pf-rig.down { background: var(--ink-3); }
.pf-status .txt { font: 12px var(--mono); color: var(--ink-2); white-space: nowrap; }
.pf-status .txt b { color: var(--accent); font-weight: 500; }

.pf-panel { flex: 0 0 292px; width: 292px; overflow-y: auto; border-left: 1px solid var(--line); background: var(--bg-2); padding: 12px 10px 16px; display: flex; flex-direction: column; gap: 12px; user-select: none; }
.pf-sec .eyebrow { margin: 0 4px 5px; }
.krow { display: flex; align-items: center; gap: 8px; padding: 2px 4px; border-radius: 5px; cursor: pointer; }
.krow:hover { background: var(--panel); }
.krow.on { background: var(--accent-soft); } .krow.on .lab { color: var(--accent); }
.kchip { flex: 0 0 46px; text-align: center; font: 500 11.5px var(--mono); color: var(--key); border: 1px solid var(--line-2); border-radius: 4px; padding: 1px 0; background: var(--panel); }
.kchip.none { color: var(--ink-3); border-style: dashed; }
.krow .lab { font-size: 12.5px; color: var(--ink-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hint { font-size: 11.5px; color: var(--ink-3); margin: 0 4px; line-height: 1.45; }

.pf-log { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; border-left: 1px solid var(--line); background: var(--bg); }
.tabs { flex: 0 0 auto; display: flex; gap: 2px; padding: 8px 10px 0; border-bottom: 1px solid var(--line); background: var(--bg-2); }
.tab { height: 28px; padding: 0 14px; border: 1px solid transparent; border-bottom: 0; border-radius: 6px 6px 0 0; background: transparent; color: var(--ink-3); font: 600 13px var(--cond); cursor: pointer; }
.tab:hover { color: var(--ink); } .tab.on { color: var(--ink); background: var(--bg); border-color: var(--line); margin-bottom: -1px; }
.bar { flex: 0 0 auto; display: flex; align-items: center; gap: 10px; padding: 7px 10px; flex-wrap: wrap; }
.bar .sp { flex: 1 1 0; }
.pane { flex: 1 1 auto; overflow: auto; padding: 0 10px 10px; display: none; font: 12px/1.5 var(--mono); }
.pane.on { display: block; }
.line { white-space: nowrap; } .line .t { color: var(--ink-3); } .line .k { display: inline-block; width: 62px; }
.event .k { color: var(--info); } .switch .k { color: var(--key); } .mode .k { color: var(--accent); } .player .k { color: #c08cf0; } .machine .k { color: #6fcf8a; } .sent .k { color: var(--ok); }
.line .d { color: var(--ink-3); }
table { border-collapse: collapse; width: 100%; } td { padding: 2px 10px 2px 0; vertical-align: top; border-bottom: 1px solid var(--bg-2); color: var(--ink-2); }
td.v { color: var(--ink); word-break: break-all; } tr.fresh td { background: var(--accent-soft); }
</style></head><body>
<div id="app">
 <div class="pf-body">
  <div class="pf-main">
   <div class="pf-stagewrap"><div class="pf-stage"><img id="pf" src="/stream" alt="playfield"></div></div>
   <div class="pf-status">
    <span class="pf-rig down" id="rig">waiting for the game</span>
    <span class="txt" id="note"></span><span class="txt" id="score"></span>
    <span class="sp"></span>
    <button class="btn sm" id="drain" title="Send a ball home to the trough (B)">Drain a ball</button>
   </div>
  </div>
  <div class="pf-panel" id="keys"></div>
  <div class="pf-log">
   <div class="tabs" id="tabs"></div>
   <div class="bar">
    <input type="text" id="filter" placeholder="show only lines with…" size="24">
    <label><input type="checkbox" id="quiet" checked>hide timer and switch chatter</label>
    <label><input type="checkbox" id="follow" checked>follow</label>
    <button class="btn sm" id="clear">Clear</button>
    <span class="sp"></span>
    <input type="text" id="post" placeholder="post an event by name" size="24"><button class="btn sm primary" id="send">Post</button>
   </div>
   <div class="pane on" id="log"></div>
   <div class="pane" id="modes"></div>
   <div class="pane" id="values"></div>
   <div class="pane" id="machine"></div>
  </div>
 </div>
</div>
<script>
const $ = id => document.getElementById(id);
const get = (path) => fetch(path).then(r => r.json()).catch(() => ({}));
let layout = {switches: [], keys: {}}, seen = 0, held = {}, last = {}, lastM = {};
const NOISY = /^(timer_|sw_|s_.*_(active|inactive)$|.*_tick$|balldevice_.*_(ok_to_receive|ball_count_changed)|flipper_|.*_hit$|machine_var_|player_(score|[a-z_]+)$|bcp_)/;
const tabs = {log: "Events", modes: "Modes", values: "Player", machine: "Machine"};
for (const [id, name] of Object.entries(tabs)) {
  const b = document.createElement("button"); b.textContent = name; b.className = "tab" + (id === "log" ? " on" : "");
  b.onclick = () => { document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id === id)); document.querySelectorAll(".tab").forEach(x => x.classList.toggle("on", x === b)); };
  $("tabs").appendChild(b);
}
const sw = (name, state) => get(`/do/switch?name=${encodeURIComponent(name)}&state=${state}`);
const SHOWN = {LEFT: "Left", RIGHT: "Right", UP: "Up", DOWN: "Down", SPACE: "Space", SEMICOLON: ";", COMMA: ",", PERIOD: ".", SLASH: "/", APOSTROPHE: "'", ENTER: "Enter"};
function keyOf(name) { for (const [k, v] of Object.entries(layout.keys)) if (v[0] === name) return k; return ""; }
function pretty(name) { const t = name.replace(/^s_/, "").replace(/_/g, " "); return t.charAt(0).toUpperCase() + t.slice(1); }
function press(s) { sw(s.name, s.holds || s.by === "drain" ? "on" : "hit"); }
function build() {
  const groups = [["Cabinet", s => s.by === "cabinet"], ["Shots", s => ["left", "right"].includes(s.by) && !/target|extra/.test(s.name)],
    ["Targets", s => /target|extra/.test(s.name)], ["Lanes and spinners", s => ["fall", "pass"].includes(s.by)],
    ["Bumpers and slingshots", s => s.by === "bounce"], ["Balls", s => ["drain", "lane"].includes(s.by)]];
  const panel = $("keys"); panel.innerHTML = "";
  for (const [title, pick] of groups) {
    const list = layout.switches.filter(pick); if (!list.length) continue;
    list.sort((a, b) => (keyOf(a.name) ? 0 : 1) - (keyOf(b.name) ? 0 : 1));
    const sec = document.createElement("div"); sec.className = "pf-sec"; sec.innerHTML = `<div class="eyebrow">${title}</div>`;
    for (const s of list) {
      const k = keyOf(s.name), row = document.createElement("div"); row.className = "krow"; row.dataset.sw = s.name;
      row.innerHTML = `<span class="kchip${k ? "" : " none"}">${k ? (SHOWN[k] || k) : "click"}</span><span class="lab">${pretty(s.name)}</span>`;
      if (/flipper/.test(s.name)) { row.onmousedown = () => sw(s.name, "on"); row.onmouseup = row.onmouseleave = () => sw(s.name, "off"); }
      else row.onclick = () => press(s);
      sec.appendChild(row);
    }
    if (title === "Balls") { const r = document.createElement("div"); r.className = "krow"; r.innerHTML = '<span class="kchip">B</span><span class="lab">Drain a ball</span>'; r.onclick = () => get("/do/drain"); sec.appendChild(r); }
    panel.appendChild(sec);
  }
  const hint = document.createElement("div"); hint.className = "hint";
  hint.textContent = "Click the playfield to close the nearest switch. The keys are the Spike 2 emulator's, and the display window uses them too.";
  panel.appendChild(hint);
}
$("drain").onclick = () => get("/do/drain");
$("pf").onclick = e => {
  const r = e.target.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width * 540 - 20) / 500 * 100, y = ((e.clientY - r.top) / r.height * 1080 - 20) / 1040 * 200;
  let best = null, gap = 6;
  for (const s of layout.switches) { if (!s.at) continue; const d = Math.hypot(s.at[0] - x, s.at[1] - y); if (d < gap) { gap = d; best = s; } }
  if (best) press(best);
};
const CODES = {ArrowLeft: "LEFT", ArrowRight: "RIGHT", ArrowUp: "UP", ArrowDown: "DOWN", Slash: "SLASH", Space: "SPACE", Period: "PERIOD", Comma: "COMMA", Semicolon: "SEMICOLON", Quote: "APOSTROPHE", Enter: "ENTER"};
function keyName(e) { if (CODES[e.code]) return CODES[e.code]; if (/^Key[A-Z]$/.test(e.code)) return e.code.slice(3); if (/^Digit\d$/.test(e.code)) return e.code.slice(5); if (/^F\d+$/.test(e.code)) return e.code; return ""; }
addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT" && e.target.type === "text") return;
  if (e.repeat) { if (layout.keys[keyName(e)]) e.preventDefault(); return; }
  const name = keyName(e);
  if (name === "B" && !layout.keys.B) { e.preventDefault(); get("/do/drain"); return; }
  const k = layout.keys[name]; if (!k) return; e.preventDefault();
  held[e.code] = k[0]; sw(k[0], "on");
});
addEventListener("keyup", e => { const name = held[e.code]; if (!name) return; delete held[e.code]; const k = layout.keys[keyName(e)]; if (!(k && k[1])) sw(name, "off"); });
addEventListener("blur", () => { for (const name of Object.values(held)) sw(name, "off"); held = {}; });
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
    $("rig").className = "pf-rig" + (s.connected ? "" : " down"); $("rig").textContent = s.connected ? layout.game + " · virtual hardware" : "waiting for the game";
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
    document.querySelectorAll(".krow[data-sw]").forEach(b => b.classList.toggle("on", on.has(b.dataset.sw)));
  }
  setTimeout(tick, 200);
}
get("/layout").then(l => { layout = l; document.title = l.title || ("Dev console: " + l.game); build(); tick(); });
</script></body></html>
"""
