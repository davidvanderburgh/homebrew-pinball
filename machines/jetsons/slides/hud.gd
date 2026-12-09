extends MPFSlide
## The Jetsons HUD, a space-age console:
##   score console   one console along the bottom with a screen built in for
##                   each player; the player at the flippers has the lit one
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

var _since := 1.0
var _time := 0.0
var _up := 1            # the player at the flippers
var _said := ""         # what the banner last announced
var _banner_home := 0.0


func _ready() -> void:
	$TV/Clip.show_clip(["idle"])
	_banner_home = $TV/Banner.position.x
	$TV/Banner.visible = false
	_seats(1, 1)


func _process(delta: float) -> void:
	_time += delta
	_since += delta
	if _since >= 0.1:
		_since = 0.0
		_read()
	$TV/Star1.rotation = _time * 0.6
	$TV/Star2.rotation = -_time * 0.6
	for n in range(1, 7):
		$Info/George/Buttons.get_node("B%d/Burst" % n).rotation = _time * 0.5 + n
	_seats(_up, MPF.game.players.size())


## Light the score screen of the player who is up; the console's other three stay dark.
func _seats(up: int, playing: int) -> void:
	for n in range(1, 5):
		var glass: ColorRect = $Players.get_node("P%d" % n)
		var star: TextureRect = $Players.get_node("Star%d" % n)
		var is_up := n == up
		var in_game := n <= playing
		glass.color = GLASS_UP if is_up else GLASS
		star.visible = is_up
		star.rotation = _time * 0.8
		var num: Label = glass.get_node("Num")
		var score: Label = glass.get_node("Score")
		num.add_theme_color_override("font_color", NAVY if is_up else TEAL)
		num.modulate.a = 1.0 if in_game else 0.45
		if in_game:
			score.text = _commas(int(MPF.game.players[n - 1].get("score", 0)))
			score.add_theme_font_size_override("font_size", _fit(score, 88 if is_up else 56))
			score.add_theme_color_override("font_color", NAVY if is_up else CREAM)
		else:
			score.text = "PRESS START" if playing > 0 and n == playing + 1 else ""
			score.add_theme_color_override("font_color", DIM_TEXT)
			score.add_theme_font_size_override("font_size", 40)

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
		_announce(stage)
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
			_announce("EPISODE IS LIT")
			$Info/George/Hint.text = "SHOOT THE SCOOP TO START IT"
		else:
			$Info/George/Title.text = "Push the buttons, George!"
			_said = ""
			$Info/George/Hint.text = "%d MORE TO LIGHT AN EPISODE" % (6 - spelled)
		$TV/Clip.show_clip(["idle"])


## Slide the sign in over the bottom of the picture, hold it, and slide it away. Once per new thing to say.
func _announce(text: String) -> void:
	if text == "" or text == _said:
		return
	_said = text
	var banner: Control = $TV/Banner
	var words: Label = banner.get_node("Text")
	words.text = text
	words.add_theme_font_size_override("font_size", _fit(words, 56))
	banner.visible = true
	banner.position.x = _banner_home - 1000.0
	var slide := create_tween()
	slide.tween_property(banner, "position:x", _banner_home, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	slide.tween_interval(3.0)
	slide.tween_property(banner, "position:x", _banner_home - 1000.0, 0.3)
	slide.tween_callback(func() -> void: banner.visible = false)


## The largest size, up to `most`, at which a label's text fits its width: 10,000,000,000 has to fit.
func _fit(label: Label, most: int) -> int:
	var font := label.get_theme_font("font")
	var room := label.size.x - 36.0
	var size := most
	while size > 20 and font.get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > room:
		size -= 2
	return size


func _slug(text: String) -> String:
	return text.to_lower().replace(" ", "_")


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("-" if n < 0 else "") + digits + out
