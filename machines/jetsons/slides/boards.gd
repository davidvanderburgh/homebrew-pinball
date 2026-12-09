extends Control
## The high score boards, in attract: they take the television in turn with
## the show's opening. attract.gd calls tick(delta, records) every frame with
## the machine value pincore_records (JSON, core/pincore/records.py).
## First the grand champions, then the champion of each episode, six to a page.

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

@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")


func tick(delta: float, records: String) -> void:
	_time += delta
	$Back.position.x = -150.0 + 60.0 * sin(_time * 0.25)
	if records != _json:
		_json = records
		_read(records)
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


func _read(records: String) -> void:
	_pages.clear()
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
		_text(row, str(rows[n][0]), 0.0, wide * (0.1 if grand else 0.5), TEAL if grand else CREAM, HORIZONTAL_ALIGNMENT_LEFT, 40 if grand else 28)
		_text(row, str(rows[n][1]), wide * (0.14 if grand else 0.5), wide * 0.16, YELLOW, HORIZONTAL_ALIGNMENT_LEFT, 40 if grand else 30)
		_text(row, str(rows[n][2]), wide * 0.5, wide * 0.5, CREAM, HORIZONTAL_ALIGNMENT_RIGHT, 40 if grand else 30)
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