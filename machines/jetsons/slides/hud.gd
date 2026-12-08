extends MPFSlide
## The Jetsons HUD: the score, all four players' scores, the ball, George's six buttons, the running
## episode (stage, goal, value, clock), the television, and which shots are lit.
## It reads the current player's values from MPF ten times a second.

const SHOTS := ["scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right"]
const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const ORANGE := Color(1.0, 0.58, 0.2)
const DIM_TEXT := Color(0.5, 0.62, 0.8)
const BUTTON_OFF := Color(0.42, 0.45, 0.62)

var _since := 1.0
var _time := 0.0
var _lit_box: StyleBoxFlat
var _unlit_box: StyleBoxFlat
var _lit := {}          # shot name: true while lit


func _ready() -> void:
	_unlit_box = $Shots/scoop.get_theme_stylebox("panel")
	_lit_box = _unlit_box.duplicate()
	_lit_box.bg_color = ORANGE
	_lit_box.border_color = CREAM
	$TV/Clip.show_clip(["idle"])


func _process(delta: float) -> void:
	_time += delta
	_since += delta
	if _since >= 0.1:
		_since = 0.0
		_read()
	# lit things breathe and their stars turn
	var beat := 0.5 + 0.5 * sin(_time * 5.0)
	for shot in SHOTS:
		var box: Panel = $Shots.get_node(shot)
		box.self_modulate = Color(1, 1, 1).lerp(Color(1.25, 1.25, 1.1), beat) if shot in _lit else Color(1, 1, 1)
		box.get_node("Burst").rotation = _time * 0.8
	for n in range(1, 7):
		$George/Buttons.get_node("B%d/Burst" % n).rotation = _time * 0.5 + n


func _read() -> void:
	var p: Dictionary = MPF.game.player
	if p.is_empty():
		return
	var score := _commas(int(p.get("score", 0)))
	$Score.text = score
	$Score.add_theme_font_size_override("font_size", 200 if score.length() <= 9 else 150)
	var now := int(p.get("number", 1))
	for n in range(1, 5):
		var seat: Panel = $Players.get_node("P%d" % n)
		var playing: bool = n <= MPF.game.players.size()
		var up: bool = n == now
		seat.modulate = Color(1, 1, 1, 1.0 if playing else 0.4)
		seat.add_theme_stylebox_override("panel", _lit_box if up else _unlit_box)
		seat.get_node("Num").add_theme_color_override("font_color", NAVY if up else ORANGE)
		seat.get_node("Score").add_theme_color_override("font_color", NAVY if up else CREAM)
		seat.get_node("Score").text = _commas(int(MPF.game.players[n - 1].get("score", 0))) if playing else ""
	$Ball/Text.text = "BALL %d" % int(p.get("ball", 1))
	$Won/Text.text = "EPISODES %d" % int(p.get("episodes_won", 0))

	var in_episode: bool = int(p.get("episode_on", 0)) == 1
	var ready: bool = int(p.get("episode_ready", 0)) == 1
	$Episode.visible = in_episode
	$George.visible = not in_episode
	if in_episode:
		var title := str(p.get("episode_title", ""))
		var stage := str(p.get("episode_stage_title", ""))
		$Episode/Title.text = title.capitalize()
		$Episode/Stage.text = "STAGE %d OF %d  -  %s" % [
			int(p.get("episode_stage", 0)), int(p.get("episode_stages", 0)), stage]
		$Episode/Goal.text = str(p.get("episode_goal", ""))
		$Episode/Value.text = _commas(int(p.get("episode_value", 0)))
		$Episode/Stat.text = str(p.get("episode_stat", ""))
		var left := int(p.get("episode_time", -1))
		$Episode/Clock.visible = left >= 0
		$Episode/Clock/Left.text = str(left)
		$TV/Clip.show_clip(["%s/%s" % [_slug(title), _slug(stage)], "%s/episode" % _slug(title), "idle"])
	else:
		var spelled := 0
		for n in range(1, 7):
			var on: bool = ready or int(p.get("george_%d" % n, 0)) == 1
			spelled += int(on)
			var button: Control = $George/Buttons.get_node("B%d" % n)
			button.get_node("Burst").visible = on
			button.get_node("Dome").modulate = Color(1, 1, 1) if on else BUTTON_OFF
			button.get_node("Letter").add_theme_color_override("font_color", CREAM if on else DIM_TEXT)
		if ready:
			$George/Title.text = "Episode is lit!"
			$George/Hint.text = "SHOOT THE SCOOP TO START IT"
		else:
			$George/Title.text = "Push the buttons, George!"
			$George/Hint.text = "SPELL GEORGE TO LIGHT AN EPISODE  -  %d TO GO" % (6 - spelled)
		$TV/Clip.show_clip(["idle"])

	var lit := str(p.get("episode_lit", "")).split(",", false)
	if not in_episode and ready:
		lit = PackedStringArray(["scoop"])
	_lit.clear()
	for shot in SHOTS:
		var box: Panel = $Shots.get_node(shot)
		var on: bool = shot in lit
		if on:
			_lit[shot] = true
		box.add_theme_stylebox_override("panel", _lit_box if on else _unlit_box)
		box.get_node("Name").add_theme_color_override("font_color", NAVY if on else DIM_TEXT)
		box.get_node("Burst").visible = on


func _slug(text: String) -> String:
	return text.to_lower().replace(" ", "_")


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("-" if n < 0 else "") + digits + out
