extends Control
## The high score boards, in attract: they take the television in turn with
## the show's opening. attract.gd calls tick(delta, records) every frame with
## the machine value pincore_records (JSON, core/pincore/records.py).
## First the grand champions, then the champion of each episode, six to a page,
## then the TROPHY ROOM (core/pincore/players.py): the saved players ranked by
## trophies, and a wall of trophies for each of the top three, won ones lit.
## Before them all, how to play. The flippers step through the screens, either
## way; left alone they turn by themselves.

const CREAM := Color(1.0, 0.97, 0.84)
const YELLOW := Color(1.0, 0.86, 0.3)
const TEAL := Color(0.45, 0.9, 0.92)
const CLIP := 9.0          # seconds of the opening between boards
const PAGE := 5.5          # seconds a page is up
const PER_PAGE := 6
const ROW := 62.0

var _json := ""
var _pages: Array = []     # each: [title, [[left, middle, right], ...]]
var _at := -1              # the page showing; -1 while the opening plays
var _left := CLIP
var _time := 0.0
var _step := 0             # the flippers' count when last looked
var _stepped := false      # it has been looked at once
var _cup: Texture2D = preload("res://art/trophy.png")

@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")


func tick(delta: float, records: String, players: String = "", trophies: String = "", step: int = 0) -> void:
	_time += delta
	$Back.position.x = -150.0 + 60.0 * sin(_time * 0.25)
	if records + players + trophies != _json:
		_json = records + players + trophies
		_read(records)
		_read_players(players, trophies)
	if step != _step:                                 # a flipper: that many screens on, or back
		if _stepped:
			_turn(step - _step)
		_step = step
		_stepped = true
		return
	_left -= delta
	if _left > 0.0:
		return
	if _pages.is_empty() or _at + 1 >= _pages.size():
		_at = -1
		_left = CLIP
		_fade(false)
	else:
		_at += 1
		_left = PAGE
		_show(_pages[_at])


## Move `by` screens: the opening counts as one, between the last page and the first.
func _turn(by: int) -> void:
	var screens := _pages.size() + 1
	_at = posmod(_at + 1 + by, screens) - 1
	if _at < 0:
		_left = CLIP
		_fade(false)
	else:
		_left = PAGE * 2.5                             # chosen by hand: it stays a while
		_show(_pages[_at])


func _read(records: String) -> void:
	_pages.clear()
	_pages.append(["How to play", [
		["START", "", "PLAY A GAME"],
		["LEFT FLIPPER + START", "", "PLAY AS A SAVED PLAYER"],
		["BOTH FLIPPERS + START", "", "CO-OP: SHARE ONE SEASON"],
		["HOLD BOTH FLIPPERS", "", "CHALLENGE: ONE MODE, ONE BALL"],
		["A FLIPPER", "", "THE NEXT SCREEN"]]])
	var data = JSON.parse_string(records)
	if typeof(data) != TYPE_DICTIONARY:
		return
	var grand: Array = data.get("grand", [])
	if not grand.is_empty():
		var rows := []    # (its own name: the pages below are built in _champions)
		for n in range(grand.size()):
			rows.append(["%d" % (n + 1), str(grand[n][0]), _commas(int(grand[n][1]))])
		_pages.append(["Grand champions", rows])
	_champions("Episode champions", data.get("modes", {}))
	_champions("Challenge champions", data.get("challenge", {}))


## The trophy room: everyone ranked, then a wall for each of the top three.
func _read_players(players: String, trophies: String) -> void:
	var data = JSON.parse_string(players)
	if typeof(data) != TYPE_DICTIONARY or trophies == "":
		return
	var all: Array = data.get("players", [])
	if all.is_empty():
		return
	all.sort_custom(func(a, b): return a["trophies"].size() > b["trophies"].size())
	var list := trophies.split(";", false)
	var rows := []
	for n in range(mini(all.size(), PER_PAGE)):
		rows.append(["%d" % (n + 1), str(all[n]["name"]), "%d OF %d TROPHIES" % [all[n]["trophies"].size(), list.size()]])
	_pages.append(["Trophy room", rows])
	for n in range(mini(all.size(), 3)):
		_pages.append(["%s: %d of %d" % [all[n]["name"], all[n]["trophies"].size(), list.size()], list, all[n]["trophies"]])


## A wall of every trophy, four across: the ones this player has won are lit.
func _wall(page: Array) -> void:
	$Title.text = page[0]
	for row in $Rows.get_children():
		row.queue_free()
	var list: PackedStringArray = page[1]
	var won: Array = page[2]
	var wide: float = $Rows.size.x / 4.0
	var tall: float = minf(66.0, $Rows.size.y / ceilf(list.size() / 4.0))
	for n in range(list.size()):
		var bits := list[n].split("|")
		var has: bool = won.has(bits[0])
		var cell := Control.new()
		cell.size = Vector2(wide, tall)
		cell.position = Vector2((n % 4) * wide, (n / 4) * tall + 30.0)
		cell.modulate = Color(1, 1, 1, 0)
		var cup := TextureRect.new()
		cup.texture = _cup
		cup.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		cup.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		cup.size = Vector2(40, tall - 8)
		cup.modulate = Color(1, 1, 1) if has else Color(0.16, 0.2, 0.42)
		cell.add_child(cup)
		var label := Label.new()
		label.text = bits[1] if bits.size() > 1 else bits[0]
		label.add_theme_font_override("font", _font)
		label.add_theme_font_size_override("font_size", 15)
		label.add_theme_color_override("font_color", YELLOW if has else Color(0.4, 0.48, 0.7))
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.autowrap_mode = TextServer.AUTOWRAP_WORD
		label.position = Vector2(46, 0)
		label.size = Vector2(wide - 50, tall - 8)
		cell.add_child(label)
		$Rows.add_child(cell)
		var arrive := create_tween().set_parallel(true)
		arrive.tween_property(cell, "position:y", cell.position.y - 30.0, 0.3).set_delay(0.025 * n).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		arrive.tween_property(cell, "modulate:a", 1.0, 0.2).set_delay(0.025 * n)
	_fade(true)


## Pages of the best of each board in `modes`, six to a page.
func _champions(title: String, modes: Dictionary) -> void:
	var rows := []
	for mode in modes:
		var top: Array = modes[mode].get("top", [])
		if top.is_empty():
			continue
		rows.append([str(modes[mode].get("title", mode)), str(top[0][0]), _commas(int(top[0][1]))])
		if rows.size() == PER_PAGE:
			_pages.append([title, rows])
			rows = []
	if not rows.is_empty():
		_pages.append([title, rows])


func _show(page: Array) -> void:
	if page.size() > 2:
		return _wall(page)
	$Title.text = page[0]
	for row in $Rows.get_children():
		row.queue_free()
	var rows: Array = page[1]
	var wide: float = $Rows.size.x
	for n in range(rows.size()):
		var row := Control.new()
		row.size = Vector2(wide, ROW)
		row.position = Vector2(300.0, n * ROW)
		row.modulate.a = 0.0
		var grand: bool = str(rows[n][0]).length() <= 2
		var words: bool = not str(rows[n][2]).left(1).is_valid_int() or str(rows[n][2]).contains(" ")     # not a score
		if str(rows[n][1]) == "":                     # two columns: what to press, and what it does
			_text(row, str(rows[n][0]), 0.0, wide * 0.42, YELLOW, HORIZONTAL_ALIGNMENT_LEFT, 26)
			_text(row, str(rows[n][2]), wide * 0.42, wide * 0.58, CREAM, HORIZONTAL_ALIGNMENT_RIGHT, 26)
			$Rows.add_child(row)
			var come := create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			come.tween_property(row, "position:x", 0.0, 0.35).set_delay(0.09 * n)
			come.tween_property(row, "modulate:a", 1.0, 0.2).set_delay(0.09 * n)
			continue
		_text(row, str(rows[n][0]), 0.0, wide * (0.1 if grand else 0.5), TEAL if grand else CREAM, HORIZONTAL_ALIGNMENT_LEFT, 40 if grand else 28)
		_text(row, str(rows[n][1]), wide * (0.14 if grand else 0.5), wide * 0.16, YELLOW, HORIZONTAL_ALIGNMENT_LEFT, 40 if grand else 30)
		_text(row, str(rows[n][2]), wide * 0.4, wide * 0.6, CREAM, HORIZONTAL_ALIGNMENT_RIGHT, 30 if words or not grand else 40)
		$Rows.add_child(row)
		var slide := create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		slide.tween_property(row, "position:x", 0.0, 0.35).set_delay(0.09 * n)        # one after the other
		slide.tween_property(row, "modulate:a", 1.0, 0.2).set_delay(0.09 * n)
	_fade(true)


func _text(row: Control, text: String, x: float, wide: float, color: Color, align: int, size: int) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.horizontal_alignment = align
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.clip_text = true
	label.position = Vector2(x, 0)
	label.size = Vector2(wide, ROW)
	row.add_child(label)


func _fade(up: bool) -> void:
	if up and not visible:
		visible = true
		modulate.a = 0.0
	var fade := create_tween()
	fade.tween_property(self, "modulate:a", 1.0 if up else 0.0, 0.4)
	if not up:
		fade.tween_callback(hide)


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return digits + out