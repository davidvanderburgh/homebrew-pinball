extends MPFSlide
## The Jetsons HUD, one frame docked to the screen's edges:
##   top bar      logo, what is going on, ball, episodes won
##   side panel   George's six buttons, or the running episode
##   shot strip   which shots are lit
##   score bar    every player's score, the one at the flippers wide and lit
## The television plays in the scene behind. It reads MPF ten times a second.

const SHOTS := ["scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right"]
const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const ORANGE := Color(1.0, 0.58, 0.2)
const TEAL := Color(0.45, 0.9, 0.92)
const DIM_TEXT := Color(0.5, 0.62, 0.8)
const BUTTON_OFF := Color(0.42, 0.45, 0.62)
const CLEAR := Color(0, 0, 0, 0)
const UP_WIDE := 900.0          # the score bar is 1920 wide; the others share the rest

var _since := 1.0
var _time := 0.0
var _lit := {}          # shot name: true while lit
var _up := 1            # the player at the flippers


func _ready() -> void:
	$TV/Clip.show_clip(["idle"])
	_seats(1, 1, false)


func _process(delta: float) -> void:
	_time += delta
	_since += delta
	if _since >= 0.1:
		_since = 0.0
		_read()
	# lit shots breathe and their stars turn
	var beat := 0.5 + 0.5 * sin(_time * 5.0)
	for shot in SHOTS:
		var cell: ColorRect = $Shots.get_node(shot)
		cell.color = ORANGE.lerp(Color(1.0, 0.78, 0.3), beat) if shot in _lit else CLEAR
		cell.get_node("Burst").rotation = _time * 0.8
	for n in range(1, 7):
		$Side/George/Buttons.get_node("B%d/Burst" % n).rotation = _time * 0.5 + n
	_seats(_up, MPF.game.players.size(), true, delta)


## Lay the score bar out: the player who is up takes UP_WIDE, the rest share what is left.
func _seats(up: int, playing: int, glide: bool, delta: float = 0.0) -> void:
	var small := (1920.0 - UP_WIDE) / 3.0
	var x := 0.0
	for n in range(1, 5):
		var seat: ColorRect = $Players.get_node("P%d" % n)
		var wide := UP_WIDE if n == up else small
		var ease := clampf(delta * 10.0, 0.0, 1.0) if glide else 1.0
		seat.position.x = lerpf(seat.position.x, x, ease)
		seat.size.x = lerpf(seat.size.x, wide, ease)
		seat.get_node("Score").size.x = seat.size.x
		x += wide
		var is_up := n == up
		var in_game := n <= playing
		seat.color = ORANGE if is_up else CLEAR
		var num: Label = seat.get_node("Num")
		var score: Label = seat.get_node("Score")
		num.add_theme_color_override("font_color", NAVY if is_up else TEAL)
		score.add_theme_color_override("font_color", NAVY if is_up else CREAM)
		score.add_theme_font_size_override("font_size", 96 if is_up else 48)
		num.modulate.a = 1.0 if in_game else 0.35
		score.modulate.a = 1.0 if in_game else 0.35
		if in_game:
			score.text = _commas(int(MPF.game.players[n - 1].get("score", 0)))
		else:
			score.text = "PRESS START" if playing > 0 and n == playing + 1 else ""
			if score.text != "":
				score.add_theme_font_size_override("font_size", 30)


func _read() -> void:
	var p: Dictionary = MPF.game.player
	if p.is_empty():
		return
	_up = int(p.get("number", 1))
	$Top/Ball.text = "BALL %d" % int(p.get("ball", 1))
	$Top/Won.text = "EPISODES %d" % int(p.get("episodes_won", 0))

	var in_episode: bool = int(p.get("episode_on", 0)) == 1
	var ready: bool = int(p.get("episode_ready", 0)) == 1
	$Side/Episode.visible = in_episode
	$Side/George.visible = not in_episode
	if in_episode:
		var title := str(p.get("episode_title", ""))
		var stage := str(p.get("episode_stage_title", ""))
		$Top/Title.text = title.capitalize()
		$Side/Episode/Stage.text = "STAGE %d OF %d" % [int(p.get("episode_stage", 0)), int(p.get("episode_stages", 0))]
		$Side/Episode/Name.text = stage
		$Side/Episode/Goal.text = str(p.get("episode_goal", ""))
		$Side/Episode/Value.text = _commas(int(p.get("episode_value", 0)))
		$Side/Episode/Stat.text = str(p.get("episode_stat", ""))
		var left := int(p.get("episode_time", -1))
		$Side/Episode/Clock.visible = left >= 0
		$Side/Episode/Clock/Left.text = str(left)
		$TV/Clip.show_clip(["%s/%s" % [_slug(title), _slug(stage)], "%s/episode" % _slug(title), "idle"])
	else:
		var spelled := 0
		for n in range(1, 7):
			var on: bool = ready or int(p.get("george_%d" % n, 0)) == 1
			spelled += int(on)
			var button: Control = $Side/George/Buttons.get_node("B%d" % n)
			button.get_node("Burst").visible = on
			button.get_node("Dome").modulate = Color(1, 1, 1) if on else BUTTON_OFF
			button.get_node("Letter").add_theme_color_override("font_color", CREAM if on else DIM_TEXT)
		$Side/George/Count.visible = not ready
		$Side/George/Hint.visible = not ready
		$Side/George/Count.text = str(6 - spelled)
		$Side/George/Hint.text = "BUTTON TO LIGHT AN EPISODE" if spelled == 5 else "BUTTONS TO LIGHT AN EPISODE"
		$Side/George/Shoot.text = "SHOOT THE SCOOP TO START IT" if ready else "SPELL GEORGE ON THE TARGETS"
		$Top/Title.text = "Episode is lit!" if ready else "Push the buttons, George!"
		$TV/Clip.show_clip(["idle"])

	var lit := str(p.get("episode_lit", "")).split(",", false)
	if not in_episode and ready:
		lit = PackedStringArray(["scoop"])
	_lit.clear()
	for shot in SHOTS:
		var cell: ColorRect = $Shots.get_node(shot)
		var on: bool = shot in lit
		if on:
			_lit[shot] = true
		cell.get_node("Name").add_theme_color_override("font_color", NAVY if on else DIM_TEXT)
		cell.get_node("Burst").visible = on


func _slug(text: String) -> String:
	return text.to_lower().replace(" ", "_")


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("-" if n < 0 else "") + digits + out
