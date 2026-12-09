extends MPFSlide
## The Jetsons HUD, a space-age console:
##   score screens   one per player along the bottom; the player at the
##                   flippers has the big, lit one
##   info monitor    George's six buttons, or the running episode
##   status pod      ball and episodes won, hanging from the top
##   television      clips from the show
## It reads MPF ten times a second.

const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const TEAL := Color(0.45, 0.9, 0.92)
const DIM_TEXT := Color(0.5, 0.62, 0.8)
const BUTTON_OFF := Color(0.42, 0.45, 0.62)
const GLASS := Color(0.04, 0.08, 0.22)
const GLASS_UP := Color(1.0, 0.86, 0.3)       # the lit screen of the player who is up
const SEAT_WIDE := 560.0        # a score screen at full size, as the scene draws it
const SMALL := 0.7              # the size of the screens of players who are waiting
const FLOOR := 1074.0           # where the screens stand

var _since := 1.0
var _time := 0.0
var _up := 1            # the player at the flippers


func _ready() -> void:
	$TV/Clip.show_clip(["idle"])
	_seats(1, 1, 1.0)


func _process(delta: float) -> void:
	_time += delta
	_since += delta
	if _since >= 0.1:
		_since = 0.0
		_read()
	for n in range(1, 7):
		$Info/George/Buttons.get_node("B%d/Burst" % n).rotation = _time * 0.5 + n
	_seats(_up, MPF.game.players.size(), clampf(delta * 10.0, 0.0, 1.0))


## Stand the four score screens along the console: the one that is up full size, the rest small.
func _seats(up: int, playing: int, ease: float) -> void:
	var gap := (1920.0 - SEAT_WIDE - 3.0 * SEAT_WIDE * SMALL) / 5.0
	var x := gap
	for n in range(1, 5):
		var seat: Control = $Players.get_node("P%d" % n)
		var is_up := n == up
		var in_game := n <= playing
		var size_now := 1.0 if is_up else SMALL
		var wide := SEAT_WIDE * size_now
		# the scene draws each seat SEAT_WIDE wide and scales it about its bottom centre
		seat.position.x = lerpf(seat.position.x, x + wide / 2.0 - SEAT_WIDE / 2.0, ease)
		seat.position.y = FLOOR - seat.size.y
		seat.scale = seat.scale.lerp(Vector2(size_now, size_now), ease)
		x += wide + gap
		seat.get_node("Glass").color = GLASS_UP if is_up else GLASS
		seat.modulate = Color(1, 1, 1) if in_game else Color(0.72, 0.76, 0.86)
		var num: Label = seat.get_node("Num")
		var score: Label = seat.get_node("Score")
		num.add_theme_color_override("font_color", NAVY if is_up else TEAL)
		score.add_theme_color_override("font_color", NAVY if is_up else CREAM)
		if in_game:
			score.text = _commas(int(MPF.game.players[n - 1].get("score", 0)))
			score.add_theme_font_size_override("font_size", 84 if score.text.length() <= 9 else 64)
		else:
			score.text = "PRESS START" if playing > 0 and n == playing + 1 else ""
			score.add_theme_color_override("font_color", DIM_TEXT)
			score.add_theme_font_size_override("font_size", 50)


func _read() -> void:
	var p: Dictionary = MPF.game.player
	if p.is_empty():
		return
	_up = int(p.get("number", 1))
	$Pod/Ball.text = "BALL %d" % int(p.get("ball", 1))
	$Pod/Won.text = "EPISODES %d" % int(p.get("episodes_won", 0))

	var in_episode: bool = int(p.get("episode_on", 0)) == 1
	var ready: bool = int(p.get("episode_ready", 0)) == 1
	$Info/Episode.visible = in_episode
	$Info/George.visible = not in_episode
	if in_episode:
		var title := str(p.get("episode_title", ""))
		var stage := str(p.get("episode_stage_title", ""))
		$Info/Episode/Title.text = title.capitalize()
		$Info/Episode/Stage.text = "STAGE %d OF %d  -  %s" % [
			int(p.get("episode_stage", 0)), int(p.get("episode_stages", 0)), stage]
		$Info/Episode/Goal.text = str(p.get("episode_goal", ""))
		$Info/Episode/Value.text = _commas(int(p.get("episode_value", 0)))
		$Info/Episode/Stat.text = str(p.get("episode_stat", ""))
		var left := int(p.get("episode_time", -1))
		$Info/Episode/Clock.visible = left >= 0
		$Info/Episode/Clock/Left.text = str(left)
		$TV/Clip.show_clip(["%s/%s" % [_slug(title), _slug(stage)], "%s/episode" % _slug(title), "idle"])
	else:
		var spelled := 0
		for n in range(1, 7):
			var on: bool = ready or int(p.get("george_%d" % n, 0)) == 1
			spelled += int(on)
			var button: Control = $Info/George/Buttons.get_node("B%d" % n)
			button.get_node("Burst").visible = on
			button.get_node("Dome").modulate = Color(1, 1, 1) if on else BUTTON_OFF
			button.get_node("Letter").add_theme_color_override("font_color", CREAM if on else DIM_TEXT)
		if ready:
			$Info/George/Title.text = "Episode is lit!"
			$Info/George/Hint.text = "SHOOT THE SCOOP TO START IT"
		else:
			$Info/George/Title.text = "Push the buttons, George!"
			$Info/George/Hint.text = "%d MORE TO LIGHT AN EPISODE" % (6 - spelled)
		$TV/Clip.show_clip(["idle"])


func _slug(text: String) -> String:
	return text.to_lower().replace(" ", "_")


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("-" if n < 0 else "") + digits + out
