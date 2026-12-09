extends MPFSlide
## The Jetsons HUD, in the proportions of a Stern display:
##   television   the 4:3 picture, most of the height, in the middle
##   George       on the left: his six buttons, the meter that lights an episode
##   three tiles  on the right: what is on, what to shoot, what it is worth
##   score bar    short, along the bottom: a screen for each player with their
##                score, a dot for each episode they have won and, for the
##                player at the flippers (the lit one), the ball number
## An award or a new stage takes the television over for a moment (`_card`).
## It reads MPF ten times a second.

const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const TEAL := Color(0.45, 0.9, 0.92)
const DIM_TEXT := Color(0.5, 0.62, 0.8)
const BUTTON_OFF := Color(0.42, 0.45, 0.62)
const GLASS := Color(0.04, 0.08, 0.22)
const GLASS_UP := Color(1.0, 0.86, 0.3)       # the lit screen of the player who is up
const CARD_SECONDS := 2.2

var _since := 1.0
var _time := 0.0
var _up := 1            # the player at the flippers
var _ball := 1
var _said := ""         # what the last card announced
var _won := -1          # episodes won when last looked
var _value := 0         # the running episode's value when last looked
var _title := ""        # and its title
var _intro := false     # the intro is playing
var _homes := {}        # where each piece of the HUD lives, for the fanfare to bring it back to
var _fly: Tween
const PIECES := {"George": Vector2(-1, 0), "Now": Vector2(1, 0), "Goal": Vector2(1, 0), "Worth": Vector2(1, 0), "Bar": Vector2(0, 1)}   # and the side each flies in from
var _trophies := ""     # "player:trophies won this game" when last looked
var _skills := ""       # "player:skill shots made" when last looked
var _card_tween: Tween


func _ready() -> void:
	$View/TV/Clip.show_clip(["idle"])
	$View/TV/Card.visible = false
	$View/TV/Menu.visible = false
	_seats(1, 1)


func _process(delta: float) -> void:
	_time += delta
	_since += delta
	if _since >= 0.1:
		_since = 0.0
		_read()
	for n in range(1, 7):
		$View/George/Buttons.get_node("B%d/Burst" % n).rotation = _time * 0.5 + n
	_seats(_up, MPF.game.players.size())


## Light the score screen of the player who is up; the other three stay dark.
func _seats(up: int, playing: int) -> void:
	for n in range(1, 5):
		var seat: Control = $View/Bar.get_node("P%d" % n)
		var is_up := n == up
		var in_game := n <= playing
		seat.get_node("Glass").color = GLASS_UP if is_up else GLASS
		var num: Label = seat.get_node("Num")
		var score: Label = seat.get_node("Score")
		var saved := str(MPF.game.players[n - 1].get("profile", "")) if in_game else ""
		num.text = saved if saved != "" else "PLAYER %d" % n
		num.add_theme_color_override("font_color", NAVY if is_up else TEAL)
		num.modulate.a = 1.0 if in_game else 0.45
		var ball: Label = seat.get_node("Ball")
		ball.visible = is_up and in_game
		ball.text = "BALL %d" % _ball
		ball.add_theme_color_override("font_color", NAVY)
		# a dot for each episode this player has won, in the episode's colour
		var done := PackedStringArray()
		if in_game:
			done = str(MPF.game.players[n - 1].get("episodes_done", "")).split(",", false)
			if done.size() > 8:                      # room for eight: the latest eight
				done = done.slice(done.size() - 8)
		for d in range(1, 9):
			var dot: Panel = seat.get_node("D%d" % d)
			dot.visible = d <= done.size()
			if dot.visible:
				dot.self_modulate = Color.html(done[d - 1])
		if in_game:
			score.text = _commas(int(MPF.game.players[n - 1].get("score", 0)))
			score.add_theme_font_size_override("font_size", _fit(score, 56 if is_up else 42, 8.0))
			score.add_theme_color_override("font_color", NAVY if is_up else CREAM)
		else:
			var joinable: bool = playing > 0 and n == playing + 1 and int(MPF.game.player.get("challenge", 0)) != 1
			score.text = "PRESS START" if joinable else ""
			score.add_theme_color_override("font_color", DIM_TEXT)
			score.add_theme_font_size_override("font_size", 28)


func _read() -> void:
	var asking := str(MPF.game.machine_vars.get("pincore_initials", ""))       # a record: initials are being entered
	var p: Dictionary = MPF.game.player
	# a saved player saying who they are (core/pincore/players.py): the list, or initials for a new one
	var picking: bool = not p.is_empty() and int(p.get("profile_choosing", 0)) == 1
	var entry := str(p.get("profile_entry", "")) if picking else ""
	$View/TV/Who.visible = picking and entry == ""
	if picking and entry == "":
		$View/TV/Who.show_who(str(p.get("profile_menu", "")), int(p.get("profile_pick", 0)))
	$View/TV/Initials.visible = asking != "" or entry != ""
	if asking != "":
		$View/TV/Initials.show_entry(asking)
	elif entry != "":
		$View/TV/Initials.show_entry("%d|%s|NEW PLAYER" % [int(p.get("number", 1)), entry], "Your initials",
				"FLIPPERS CHANGE THE LETTER\nBOTH TOGETHER ENTER IT")
	var intro: bool = not p.is_empty() and int(p.get("intro_on", 0)) == 1       # a game begins (slides/intro.gd)
	if intro and not _intro:
		$View/TV/Intro.play(int(p.get("number", 1)), 3.0 if int(p.get("number", 1)) == 1 else 1.5)
		$View/TV/Menu.prepare(str(p.get("episode_menu", "")))
		if int(p.get("number", 1)) == 1:
			_fanfare()
	elif _intro and not intro:
		$View/TV/Intro.stop()
		_settle()
	_intro = intro
	if picking:
		asking = "picking"                           # the picture is taken: no menu, no bonus under it
	if p.is_empty():
		return
	_up = int(p.get("number", 1))
	_ball = int(p.get("ball", 1))
	var won := int(p.get("episodes_won", 0))

	_menu(p)
	var counting: bool = int(p.get("bonus_on", 0)) == 1
	if counting or asking != "":                 # these take the whole picture
		$View/TV/Menu.visible = false
	$View/TV/Bonus.visible = counting
	if counting:
		$View/TV/Bonus.show_bonus(str(p.get("bonus_lines", "")), int(p.get("bonus_step", 0)), int(p.get("bonus_x", 1)), int(p.get("bonus_total", 0)))
	var in_episode: bool = int(p.get("episode_on", 0)) == 1
	var ready: bool = int(p.get("episode_ready", 0)) == 1
	var value := int(p.get("episode_value", 0))
	if _won >= 0 and won > _won:
		_card("EPISODE WON", _commas(_value), _title.capitalize())
		_said = ""
	_won = won
	if in_episode:
		_value = value
		var title := str(p.get("episode_title", ""))
		_title = title
		var stage := str(p.get("episode_stage_title", ""))
		var goal := str(p.get("episode_goal", ""))
		var stage_of := "STAGE %d OF %d" % [int(p.get("episode_stage", 0)), int(p.get("episode_stages", 0))]
		var left := int(p.get("episode_time", -1))
		$View/Now/Head.text = "NOW SHOWING"
		$View/Now/Clock.text = "0:%02d" % left if left >= 0 else ""
		$View/Now/Main.text = title.capitalize()
		$View/Now/Sub.text = "%s\n%s" % [stage_of, stage]
		$View/Goal/Head.text = "GOAL"
		$View/Goal/Main.text = goal
		$View/Worth/Head.text = "EPISODE VALUE"
		$View/Worth/Main.text = _commas(value)
		$View/Worth/Main.add_theme_font_size_override("font_size", _fit($View/Worth/Main, 50, 0.0))
		$View/Worth/Sub.text = str(p.get("episode_stat", ""))
		$View/TV/Clip.show_clip(["%s/%s" % [_slug(title), _slug(stage)], "%s/episode" % _slug(title), "idle"])
		if stage != _said:
			_said = stage
			_card(stage_of, stage, goal)
	else:
		$View/Now/Head.text = "NOW SHOWING"
		$View/Now/Clock.text = ""
		$View/Now/Main.text = "Episode is lit!" if ready else "Station break"
		$View/Now/Sub.text = "" if ready else "NO EPISODE ON THE AIR"
		$View/Goal/Head.text = "SHOOT"
		$View/Goal/Main.text = "THE SCOOP TO START THE EPISODE" if ready else "THE SIX TARGETS TO SPELL GEORGE"
		$View/Worth/Head.text = "COMING UP"
		var coming := str(p.get("episode_next", ""))
		$View/Worth/Main.text = coming if coming != "" else "A NEW EPISODE"
		$View/Worth/Main.add_theme_font_size_override("font_size", _fit($View/Worth/Main, 50, 0.0))
		$View/Worth/Sub.text = ""
		$View/TV/Clip.show_clip(["idle"])
		if ready and _said != "lit":
			_said = "lit"
			_card("GEORGE COMPLETED", "EPISODE IS LIT", "SHOOT THE SCOOP TO START IT")
		elif not ready:
			_said = ""

	# George's buttons show all the time
	var spelled := 0
	for n in range(1, 7):
		var lit: bool = int(p.get("george_%d" % n, 0)) == 1
		spelled += int(lit)
		var button: Control = $View/George/Buttons.get_node("B%d" % n)
		button.get_node("Burst").visible = lit
		button.get_node("Dome").modulate = Color(1, 1, 1) if lit else BUTTON_OFF
		button.get_node("Letter").add_theme_color_override("font_color", CREAM if lit else DIM_TEXT)
	$View/George/Hint.text = "SPELL GEORGE: +2,000,000 TO THE EPISODE" if spelled < 6 else "BOOST!"

	# skill shots: on for a few seconds after the launch
	if int(p.get("skill_on", 0)) == 1:
		var lane: String = ["LEFT", "MIDDLE", "RIGHT"][clampi(int(p.get("skill_lane", 0)), 0, 2)]
		$View/George/Hint.text = "SKILL SHOT: THE %s TOP LANE\nFLIPPERS MOVE IT  -  RAMP FOR THE SUPER" % lane
	var skills := "%d:%d" % [_up, int(p.get("skill_count", 0))]
	if _skills != "" and skills != _skills and skills.get_slice(":", 0) == _skills.get_slice(":", 0):
		var made := str(p.get("skill_last", "")).split("|")
		if made.size() == 2:
			_card("FIRST SHOT", made[0], _commas(int(made[1])))
	_skills = skills
	var trophies := "%d:%d" % [_up, int(p.get("trophy_count", 0))]            # a trophy won: say so
	if _trophies != "" and trophies != _trophies and trophies.get_slice(":", 0) == _trophies.get_slice(":", 0):
		var won_one := str(p.get("trophy_last", "")).split("|")
		if won_one.size() == 2:
			_card("TROPHY WON", won_one[0], won_one[1].to_upper())
	_trophies = trophies
	if int(p.get("coop", 0)) == 1:                   # one season for the whole table
		$View/Now/Head.text = "NOW SHOWING  -  CO-OP"
	elif int(p.get("challenge", 0)) == 1:            # one mode, one ball
		$View/Now/Head.text = "NOW SHOWING  -  CHALLENGE"


## A game begins. The opening fills the whole display with the logo on it; then the picture pulls back into
## the television as the set fades in round it, a space car swoops across, and the rest of the HUD flies in
## from the sides and settles with a little bounce.
func _fanfare() -> void:
	var view: Control = $View
	var tv: Control = $View/TV
	var clip: Control = $View/TV/Clip
	if _homes.is_empty():
		_homes["TV"] = tv.position
		for piece in PIECES:
			_homes[piece] = view.get_node(piece).position
	if _fly:
		_fly.kill()
	_fly = create_tween().set_parallel(true)
	var hold := 1.1                                   # seconds the picture stays full
	var back := 1.0                                   # seconds it takes to pull back
	# the television, grown about the middle of its picture until the picture covers the display
	tv.pivot_offset = clip.position + clip.size / 2.0
	tv.scale = Vector2.ONE * maxf(view.size.x / clip.size.x, view.size.y / clip.size.y) * 1.03
	tv.position = Vector2(_homes["TV"].x, view.size.y / 2.0 - tv.pivot_offset.y)
	$View/TV/Set.modulate.a = 0.0
	var antenna: Control = $View/TV/Antenna
	antenna.pivot_offset = Vector2(antenna.size.x / 2.0, antenna.size.y)
	antenna.scale = Vector2(1.0, 0.0)
	_fly.tween_property(tv, "scale", Vector2.ONE, back).set_delay(hold).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	_fly.tween_property(tv, "position", _homes["TV"], back).set_delay(hold).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	_fly.tween_property($View/TV/Set, "modulate:a", 1.0, 0.5).set_delay(hold + 0.25).set_trans(Tween.TRANS_SINE)
	_fly.tween_property(antenna, "scale", Vector2.ONE, 0.45).set_delay(hold + back - 0.1).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	# the rest, from off the display, one after another
	var n := 0
	for piece in PIECES:
		var node: Control = view.get_node(piece)
		var from: Vector2 = PIECES[piece]
		node.pivot_offset = node.size / 2.0
		node.position = _homes[piece] + Vector2(from.x * 1000.0, from.y * 460.0 - absf(from.x) * 120.0)
		node.rotation = 0.2 * from.x
		var at := hold + 0.45 + 0.12 * n
		_fly.tween_property(node, "position", _homes[piece], 0.75).set_delay(at).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		_fly.tween_property(node, "rotation", 0.0, 0.85).set_delay(at).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
		n += 1
	# a space car across the front, in one swooping arc
	var car := TextureRect.new()
	car.texture = load("res://art/car.png")
	car.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	car.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	car.size = Vector2(420, 280)
	car.pivot_offset = car.size / 2.0
	car.z_index = 60
	car.position = Vector2(-600, 400)
	view.add_child(car)
	var wide: float = view.size.x
	_fly.tween_method(func(t: float) -> void:
		car.position = Vector2(lerpf(-500.0, wide + 120.0, t), 430.0 - 300.0 * sin(t * PI))
		car.rotation = lerpf(-0.45, 0.4, t)
		car.scale = Vector2.ONE * lerpf(1.25, 0.7, t), 0.0, 1.0, 1.15).set_delay(hold - 0.25).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_fly.tween_callback(car.queue_free).set_delay(hold + 1.0)


## Everything where it lives: the fanfare is over, or was cut short.
func _settle() -> void:
	if _homes.is_empty():
		return
	if _fly:
		_fly.kill()
		_fly = null
	var tv: Control = $View/TV
	tv.scale = Vector2.ONE
	tv.position = _homes["TV"]
	$View/TV/Set.modulate.a = 1.0
	$View/TV/Antenna.scale = Vector2.ONE
	for piece in PIECES:
		var node: Control = $View.get_node(piece)
		node.position = _homes[piece]
		node.rotation = 0.0
	for child in $View.get_children():
		if child is TextureRect and child.z_index == 60:      # the space car, if it was still crossing
			child.queue_free()


## The choose-your-episode screen (slides/menu.gd): up before a player's first launch.
func _menu(p: Dictionary) -> void:
	var choosing: bool = int(p.get("episode_choosing", 0)) == 1
	$View/TV/Menu.visible = choosing
	if choosing:
		$View/TV/Menu.show_menu(str(p.get("episode_menu", "")), int(p.get("episode_pick", 0)), int(p.get("episode_variant", 0)))
		$View/TV/Menu.lock(int(p.get("episode_locked", 0)) == 1)


## Take the television over for a moment: three lines over the darkened picture, then back to the clip.
func _card(top: String, big: String, bottom: String) -> void:
	var card: Control = $View/TV/Card
	card.get_node("Top").text = top
	card.get_node("Big").text = big
	card.get_node("Big").add_theme_font_size_override("font_size", _fit(card.get_node("Big"), 150, 60.0))
	card.get_node("Bottom").text = bottom
	if _card_tween:
		_card_tween.kill()
	card.visible = true
	card.modulate.a = 0.0
	_card_tween = create_tween()
	_card_tween.tween_property(card, "modulate:a", 1.0, 0.15)
	_card_tween.tween_interval(CARD_SECONDS)
	_card_tween.tween_property(card, "modulate:a", 0.0, 0.25)
	_card_tween.tween_callback(func() -> void: card.visible = false)


## The largest size, up to `most`, at which a label's text fits its width: 10,000,000,000 has to fit.
func _fit(label: Label, most: int, spare: float = 24.0) -> int:
	var font := label.get_theme_font("font")
	var room := label.size.x - spare
	var size := most
	while size > 16 and font.get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > room:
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
