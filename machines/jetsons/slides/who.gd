extends Control
## Who is playing? Up before the first ball of a player who held the left
## flipper at Start (core/pincore/players.py). hud.gd calls show_who(menu, pick):
## menu is "NAME|trophies;...;NEW PLAYER|-1". The row picked is lit and large,
## and the list slides so it stays in the middle.

const CREAM := Color(1.0, 0.97, 0.84)
const YELLOW := Color(1.0, 0.86, 0.3)
const DIM := Color(0.5, 0.62, 0.8)
const ROW := 78.0

var _menu := ""
var _pick := 0
var _rows: Array[Control] = []
var _slide := 0.0
var _time := 0.0

@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")
@onready var _cup: Texture2D = load("res://art/trophy.png")


func show_who(menu: String, pick: int) -> void:
	if menu != _menu:
		_menu = menu
		for row in _rows:
			row.queue_free()
		_rows.clear()
		for entry in menu.split(";", false):
			_rows.append(_row(entry.get_slice("|", 0), int(entry.get_slice("|", 1))))
		_slide = float(pick)
	_pick = pick


func _row(who: String, trophies: int) -> Control:
	var row := Control.new()
	row.size = Vector2($Rows.size.x, ROW)
	row.pivot_offset = row.size / 2.0
	var label := Label.new()
	label.name = "Name"
	label.text = who
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", 50)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.size = row.size
	row.add_child(label)
	if trophies >= 0:
		var cup := TextureRect.new()
		cup.texture = _cup
		cup.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		cup.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		cup.position = Vector2(row.size.x - 150, 8)
		cup.size = Vector2(60, ROW - 16)
		row.add_child(cup)
		var count := Label.new()
		count.text = "%d" % trophies
		count.add_theme_font_override("font", _font)
		count.add_theme_font_size_override("font_size", 40)
		count.add_theme_color_override("font_color", YELLOW)
		count.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		count.position = Vector2(row.size.x - 84, 0)
		count.size = Vector2(84, ROW)
		row.add_child(count)
	$Rows.add_child(row)
	return row


func _process(delta: float) -> void:
	_time += delta
	$Back.position.x = -150.0 + 60.0 * sin(_time * 0.25)
	_slide = lerpf(_slide, float(_pick), minf(1.0, delta * 12.0))
	var middle: float = $Rows.size.y / 2.0 - ROW / 2.0
	for n in range(_rows.size()):
		var row := _rows[n]
		var off := n - _slide
		var near := clampf(1.0 - absf(off), 0.0, 1.0)
		row.position = Vector2(lerpf(0.0, 26.0, near), middle + off * ROW)
		row.scale = Vector2.ONE * lerpf(0.82, 1.08, near)
		row.modulate.a = clampf(1.15 - 0.3 * absf(off), 0.0, 1.0)
		row.get_node("Name").add_theme_color_override("font_color", YELLOW if n == _pick else CREAM)
	$Arrow.modulate.a = 0.6 + 0.4 * sin(_time * 6.0)