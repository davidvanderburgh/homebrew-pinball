extends Control
## The end-of-ball bonus on the television: each line slides in, the total
## counts up as they land, the multiplier stamps on, and the total settles.
##
## hud.gd calls show_bonus(lines, step, x, total) with the values
## core/pincore/bonus.py keeps: lines is "LABEL|count|amount;...", step how
## many lines are showing (one more for the multiplier, if it is over 1, and
## one more for the total).

const CREAM := Color(1.0, 0.97, 0.84)
const YELLOW := Color(1.0, 0.86, 0.3)
const ORANGE := Color(1.0, 0.58, 0.2)
const TEAL := Color(0.45, 0.9, 0.92)
const ROW := 58.0

var _lines := ""
var _amounts: Array[int] = []
var _rows: Array[Control] = []
var _x := 1
var _step := 0
var _showing := 0.0        # the number on screen, chasing _target
var _target := 0
var _time := 0.0

@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")


func show_bonus(lines: String, step: int, x: int, total: int) -> void:
	if lines != _lines or step < _step:
		_build(lines, x)
	while _step < step:
		_step += 1
		_reveal(_step, total)


func _process(delta: float) -> void:
	_time += delta
	if absf(_target - _showing) > 0.5:
		_showing = lerpf(_showing, float(_target), minf(1.0, delta * 9.0))
		if absf(_target - _showing) < 2000.0:
			_showing = float(_target)
	$Total.text = _commas(int(round(_showing)))
	$Back.position.x = -150.0 + 60.0 * sin(_time * 0.25)


func _build(lines: String, x: int) -> void:
	_lines = lines
	_x = x
	_step = 0
	_target = 0
	_showing = 0.0
	for row in _rows:
		row.queue_free()
	_rows.clear()
	_amounts.clear()
	for line in lines.split(";", false):
		var bits := line.split("|")
		if bits.size() < 3:
			continue
		_amounts.append(int(bits[2]))
		_rows.append(_row("%s   x %s" % [bits[0], bits[1]], _commas(int(bits[2])), CREAM))
	if x > 1:
		_rows.append(_row("BONUS MULTIPLIER", "X %d" % x, ORANGE))
	$Total.scale = Vector2.ONE
	$TotalHead.text = "BONUS"


func _row(left: String, right: String, color: Color) -> Control:
	var row := Control.new()
	row.size = Vector2($Rows.size.x, ROW)
	row.position = Vector2(0, _rows.size() * ROW)
	row.modulate.a = 0.0
	for side in range(2):
		var label := Label.new()
		label.text = left if side == 0 else right
		label.add_theme_font_override("font", _font)
		label.add_theme_font_size_override("font_size", 34)
		label.add_theme_color_override("font_color", color if side == 0 else YELLOW)
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT if side == 0 else HORIZONTAL_ALIGNMENT_RIGHT
		label.size = row.size
		row.add_child(label)
	$Rows.add_child(row)
	return row


## Step `step` has come: a line, then the multiplier, then the total.
func _reveal(step: int, total: int) -> void:
	if step <= _rows.size():
		var row := _rows[step - 1]
		row.position.x = 260.0
		var slide := create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		slide.tween_property(row, "position:x", 0.0, 0.32)
		slide.tween_property(row, "modulate:a", 1.0, 0.18)
		if step <= _amounts.size():
			_target += _amounts[step - 1]
		else:
			_target = total                       # the multiplier row
			_pop(1.25)
	else:
		_target = total
		$TotalHead.text = "TOTAL BONUS"
		_pop(1.45)


func _pop(size: float) -> void:
	$Total.pivot_offset = $Total.size / 2.0
	$Total.scale = Vector2.ONE * size
	create_tween().set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT).tween_property($Total, "scale", Vector2.ONE, 0.6)
	$Flash.color.a = 0.55
	create_tween().tween_property($Flash, "color:a", 0.0, 0.35)


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return digits + out