extends Control
## Enter your initials: up when a game ends with a record (core/pincore/records.py).
## hud.gd calls show_entry(state) with the machine value pincore_initials:
## "player|letters|place|BOARD, BOARD". The letter being chosen is lit and bobs.

const CREAM := Color(1.0, 0.97, 0.84)
const YELLOW := Color(1.0, 0.86, 0.3)
const DIM := Color(0.5, 0.62, 0.8)

var _state := ""
var _place := 0
var _time := 0.0


func show_entry(state: String, title := "New record!", hint := "FLIPPERS CHANGE THE LETTER\nLAUNCH ENTERS IT") -> void:
	$Title.text = title
	$Hint.text = hint
	if state == _state:
		return
	var bits := state.split("|")
	if bits.size() < 4:
		return
	var was := _state.split("|")
	_state = state
	_place = int(bits[2])
	$Who.text = "PLAYER %s" % bits[0]
	$Boards.text = bits[3]
	for n in range(3):
		var letter: Label = get_node("L%d" % (n + 1))
		var shown := bits[1].substr(n, 1)
		letter.text = "" if shown == "_" else ("_" if shown == " " else shown)
		letter.add_theme_color_override("font_color", YELLOW if n == _place else (CREAM if n < _place else DIM))
		get_node("U%d" % (n + 1)).color = YELLOW if n == _place else DIM
		if n == _place and (was.size() < 3 or was[1].substr(n, 1) != shown or int(was[2]) != _place):
			letter.pivot_offset = letter.size / 2.0                     # the letter changed: a little pop
			letter.scale = Vector2.ONE * 1.3
			create_tween().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT).tween_property(letter, "scale", Vector2.ONE, 0.2)


func _process(delta: float) -> void:
	_time += delta
	$Back.position.x = -150.0 + 60.0 * sin(_time * 0.25)
	for n in range(3):
		get_node("U%d" % (n + 1)).modulate.a = (0.55 + 0.45 * sin(_time * 7.0)) if n == _place else 0.6