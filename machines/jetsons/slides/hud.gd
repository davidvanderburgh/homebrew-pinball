extends MPFSlide
## The Jetsons HUD: score, player and ball, the G-E-O-R-G-E letters, the
## running episode (stage, goal, value, clock) and which shots are lit.
## It reads the current player's values from MPF ten times a second.

const SHOTS := ["scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right"]
const LIT := Color(0.15, 0.9, 1.0)
const UNLIT := Color(0.09, 0.14, 0.3)
const LIT_TEXT := Color(0.02, 0.05, 0.15)
const UNLIT_TEXT := Color(0.35, 0.42, 0.62)
const LETTER_ON := Color(1.0, 0.82, 0.2)
const LETTER_OFF := Color(0.16, 0.2, 0.38)

var _since := 1.0


func _process(delta: float) -> void:
	_since += delta
	if _since < 0.1:
		return
	_since = 0.0
	var p: Dictionary = MPF.game.player
	if p.is_empty():
		return
	$Score.text = _commas(int(p.get("score", 0)))
	$Top/Player.text = "PLAYER %d" % int(p.get("number", 1))
	$Top/Ball.text = "BALL %d" % int(p.get("ball", 1))
	$Top/Won.text = "EPISODES %d" % int(p.get("episodes_won", 0))

	var in_episode: bool = int(p.get("episode_on", 0)) == 1
	$Episode.visible = in_episode
	$George.visible = not in_episode
	if in_episode:
		$Episode/Title.text = str(p.get("episode_title", ""))
		$Episode/Stage.text = "STAGE %d OF %d   -   %s" % [
			int(p.get("episode_stage", 0)), int(p.get("episode_stages", 0)),
			str(p.get("episode_stage_title", ""))]
		$Episode/Goal.text = str(p.get("episode_goal", ""))
		$Episode/Value.text = "VALUE  %s" % _commas(int(p.get("episode_value", 0)))
		$Episode/Stat.text = str(p.get("episode_stat", ""))
		var left := int(p.get("episode_time", -1))
		$Episode/Clock.visible = left >= 0
		$Episode/Clock.text = str(left)
	else:
		var spelled := 0
		for n in range(1, 7):
			var on: bool = int(p.get("george_%d" % n, 0)) == 1
			spelled += int(on)
			$George/Letters.get_node("L%d" % n).add_theme_color_override(
				"font_color", LETTER_ON if on else LETTER_OFF)
		if int(p.get("episode_ready", 0)) == 1:
			$George/Hint.text = "EPISODE LIT  -  SHOOT THE SCOOP"
			for n in range(1, 7):
				$George/Letters.get_node("L%d" % n).add_theme_color_override("font_color", LETTER_ON)
		else:
			$George/Hint.text = "SPELL GEORGE TO LIGHT AN EPISODE  -  %d TO GO" % (6 - spelled)

	var lit := str(p.get("episode_lit", "")).split(",", false)
	if not in_episode and int(p.get("episode_ready", 0)) == 1:
		lit = PackedStringArray(["scoop"])
	for shot in SHOTS:
		var box: ColorRect = $Shots.get_node(shot)
		var on: bool = shot in lit
		box.color = LIT if on else UNLIT
		box.get_node("Name").add_theme_color_override("font_color", LIT_TEXT if on else UNLIT_TEXT)


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("-" if n < 0 else "") + digits + out
