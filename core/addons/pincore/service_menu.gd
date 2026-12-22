extends Control
## Draws the service menu: whatever core/pincore/service.py says in the machine
## value pincore_service (JSON; its layout is written at the top of that file).
## A game's slide `service` holds one of these, 1920 by 960, and gives it a font.
## Nothing here decides anything: the buttons are read by the game, not the display.

@export var font: Font

const NAVY := Color(0.04, 0.08, 0.22)
const PANEL := Color(0.07, 0.14, 0.36)
const LINE := Color(0.16, 0.25, 0.53)
const CREAM := Color(1.0, 0.97, 0.84)
const YELLOW := Color(1.0, 0.86, 0.3)
const AQUA := Color(0.45, 0.9, 0.92)
const TEAL := Color(0.18, 0.72, 0.67)
const ORANGE := Color(1.0, 0.58, 0.2)
const DIM := Color(0.5, 0.62, 0.8)
const RED := Color(0.95, 0.38, 0.33)
const ROW := 68.0
const ROWS := 9                 # rows of a list on the screen at once
const LEFT := 150.0
const WIDE := 1620.0
const TOP := 190.0

var _raw := ""
var _said := {}
var _time := 0.0
var _held := 0.0                # seconds the hold's countdown has been up


func _process(delta: float) -> void:
	_time += delta
	var raw := str(MPF.game.machine_vars.get("pincore_service", ""))
	if raw != _raw:
		_raw = raw
		var parsed = JSON.parse_string(raw) if raw != "" else null
		_said = parsed if parsed is Dictionary else {}
		_held = 0.0
		var black := get_node_or_null("../../Black")       # the slide's backdrop: a hold is drawn over the game
		if black != null:
			black.visible = str(_said.get("kind", "")) != "hold"
		queue_redraw()
	elif str(_said.get("kind", "")) == "hold":
		_held += delta
		queue_redraw()
	elif _said.get("busy", 0) or _said.get("kind", "") == "entry":
		queue_redraw()          # the waiting dots and the cursor move


func _text(text: String, at: Vector2, size: int, color: Color, align := HORIZONTAL_ALIGNMENT_LEFT, width := -1.0) -> void:
	draw_string(font, at, text, align, width, size, color)


func _box(rect: Rect2, color: Color, round := 18, border := Color(0, 0, 0, 0), thick := 0) -> void:
	var box := StyleBoxFlat.new()
	box.bg_color = color
	box.set_corner_radius_all(round)
	if thick > 0:
		box.border_color = border
		box.set_border_width_all(thick)
	draw_style_box(box, rect)


func _draw() -> void:
	if _said.is_empty() or font == null:
		return
	var kind := str(_said.get("kind", "list"))
	if kind == "hold":
		_hold()
		return
	draw_rect(Rect2(Vector2.ZERO, size), NAVY)
	if kind == "door":
		_door()
		return
	# the heading: where this screen is, its name, and a rule under both
	_text(str(_said.get("path", "")), Vector2(LEFT, 70), 28, DIM)
	_text(str(_said.get("title", "")), Vector2(LEFT, 140), 64, YELLOW)
	draw_rect(Rect2(LEFT, 162, WIDE, 4), TEAL)
	match kind:
		"level": _level()
		"switches": _switches()
		"entry": _entry()
		"message": _message()
		_: _list()
	_text(str(_said.get("help", "")), Vector2(LEFT, 915), 30, AQUA, HORIZONTAL_ALIGNMENT_CENTER, WIDE)
	if int(_said.get("frame", 0)) == 1:     # the picture's own edge, to line up with the cabinet's cut-out
		draw_rect(Rect2(Vector2(3, 3), size - Vector2(6, 6)), ORANGE, false, 6.0)


func _list() -> void:
	var rows: Array = _said.get("rows", [])
	var at := int(_said.get("at", 0))
	var first := clampi(at - ROWS / 2, 0, maxi(0, rows.size() - ROWS))
	for slot in range(mini(ROWS, rows.size())):
		var index := first + slot
		var row: Array = rows[index]
		var y := TOP + slot * ROW
		var chosen := index == at
		if chosen:
			_box(Rect2(LEFT - 24, y, WIDE + 48, ROW - 8), PANEL, 16, AQUA, 3)
		_text(str(row[0]), Vector2(LEFT, y + 44), 40, CREAM if chosen else DIM)
		var value := str(row[1]) if row.size() > 1 else ""
		if chosen and int(_said.get("edit", 0)) == 1:
			var wide := font.get_string_size("<  " + value + "  >", HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x + 40
			_box(Rect2(LEFT + WIDE - wide + 10, y + 4, wide, ROW - 16), ORANGE, 12)
			_text("<  " + value + "  >", Vector2(LEFT, y + 44), 40, NAVY, HORIZONTAL_ALIGNMENT_RIGHT, WIDE - 10)
		else:
			_text(value, Vector2(LEFT, y + 44), 40, YELLOW if chosen else DIM, HORIZONTAL_ALIGNMENT_RIGHT, WIDE)
	if rows.size() > ROWS:          # where the list is, down the right edge
		var track := ROWS * ROW - 8
		draw_rect(Rect2(LEFT + WIDE + 44, TOP, 6, track), LINE)
		draw_rect(Rect2(LEFT + WIDE + 44, TOP + track * first / rows.size(), 6, track * ROWS / rows.size()), AQUA)
	var note := str(_said.get("note", ""))
	if note != "":
		_text(note, Vector2(LEFT, 855), 34, ORANGE, HORIZONTAL_ALIGNMENT_CENTER, WIDE)


func _level() -> void:
	var level := clampi(int(_said.get("level", 0)), 0, 100)
	_text(str(level), Vector2(LEFT, 470), 220, CREAM, HORIZONTAL_ALIGNMENT_CENTER, WIDE)
	var bar := Rect2(LEFT + 160, 560, WIDE - 320, 56)
	_box(bar, PANEL, 28, LINE, 3)
	if level > 0:
		_box(Rect2(bar.position, Vector2(maxf(56.0, bar.size.x * level / 100.0), bar.size.y)), AQUA, 28)


func _switches() -> void:
	_text("PRESSED NOW", Vector2(LEFT, 230), 30, AQUA)
	_text("LAST CHANGES", Vector2(LEFT + 860, 230), 30, AQUA)
	var active: Array = _said.get("active", [])
	for index in range(mini(active.size(), 22)):
		var column := index / 11
		_text(str(active[index]), Vector2(LEFT + column * 420, 285 + (index % 11) * 52), 30, CREAM, HORIZONTAL_ALIGNMENT_LEFT, 400)
	var recent: Array = _said.get("recent", [])
	for index in range(recent.size()):
		var change: Array = recent[index]
		var y := 250 + index * 72
		var on := int(change[1]) == 1
		if index == 0:
			_box(Rect2(LEFT + 836, y, 800, 64), PANEL, 14, AQUA, 3)
		_text(str(change[0]), Vector2(LEFT + 860, y + 44), 38 if index == 0 else 32, CREAM if index == 0 else DIM)
		_text("ON" if on else "OFF", Vector2(LEFT + 860, y + 44), 38 if index == 0 else 32, YELLOW if on else RED, HORIZONTAL_ALIGNMENT_RIGHT, 750)


func _entry() -> void:
	var text := str(_said.get("text", ""))
	_box(Rect2(LEFT + 160, 250, WIDE - 320, 110), PANEL, 20, AQUA, 3)
	var cursor := "_" if fmod(_time, 1.0) < 0.5 else " "
	_text(text + cursor, Vector2(LEFT + 200, 326), 60, CREAM)
	var chars: Array = _said.get("chars", [])
	var pick := int(_said.get("pick", 0))
	var step := 96.0
	var x0 := size.x / 2.0 - pick * step
	for index in range(chars.size()):
		var x := x0 + index * step
		var chosen := index == pick
		if chosen:
			_box(Rect2(x - 62, 470, 124, 150), ORANGE, 22)
		var shown := str(chars[index])
		if shown == " ":
			shown = "SPACE" if chosen else "_"
		var far := absf(index - pick) / maxf(1.0, pick)
		_text(shown, Vector2(x - 60, 580 if chosen else 566), (34 if shown == "SPACE" else 96) if chosen else 54,
				NAVY if chosen else Color(DIM, 1.0 - 0.7 * far), HORIZONTAL_ALIGNMENT_CENTER, 120)


func _message() -> void:
	var text := str(_said.get("text", ""))
	if int(_said.get("busy", 0)) == 1:
		text = text.trim_suffix("...") + ".".repeat(1 + int(_time * 2.0) % 3)
	draw_multiline_string(font, Vector2(LEFT + 100, 430), text, HORIZONTAL_ALIGNMENT_CENTER, WIDE - 200, 52, -1, CREAM)


func _door() -> void:
	_box(Rect2(360, 250, 1200, 460), PANEL, 40, CREAM, 6)
	_text(str(_said.get("title", "")), Vector2(360, 360), 72, YELLOW, HORIZONTAL_ALIGNMENT_CENTER, 1200)
	var rows: Array = _said.get("rows", [])
	for index in range(rows.size()):
		var row: Array = rows[index]
		_text(str(row[0]), Vector2(440, 480 + index * 90), 44, AQUA)
		_text(str(row[1]), Vector2(440, 480 + index * 90), 44, CREAM, HORIZONTAL_ALIGNMENT_RIGHT, 1040)


func _hold() -> void:
	# a button is held to leave this game: a panel over the game, and a bar that fills until it does
	var share := clampf(_held * 1000.0 / maxf(1.0, float(_said.get("ms", 2000))), 0.0, 1.0)
	_box(Rect2(360, 610, 1200, 290), Color(NAVY, 0.94), 40, CREAM, 6)
	_text(str(_said.get("title", "")), Vector2(360, 700), 64, YELLOW, HORIZONTAL_ALIGNMENT_CENTER, 1200)
	_text(str(_said.get("text", "")), Vector2(360, 760), 36, AQUA, HORIZONTAL_ALIGNMENT_CENTER, 1200)
	var bar := Rect2(460, 800, 1000, 48)
	_box(bar, PANEL, 24, LINE, 3)
	if share > 0.0:
		_box(Rect2(bar.position, Vector2(maxf(48.0, bar.size.x * share), bar.size.y)), ORANGE, 24)
