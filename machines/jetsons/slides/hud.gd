extends MPFSlide
## The Jetsons HUD, in the proportions of a Stern display:
##   television   the 4:3 picture, most of the height, in the middle
##   George       on the left: his six buttons, the meter that lights an episode
##   three tiles  on the right: what is on, what to shoot, what it is worth
##   score bar    short, along the bottom: a screen for each player with their
##                score, a dot for each episode they have won and, for the
##                player at the flippers (the lit one), the ball number
## An award or a new stage takes the television over for a moment (`_card`).
## Nothing on it changes without moving: a number rolls up to its new value, words slide out and in, a
## button or a lock pops and throws a ring, points float up from what earned them, a loss shakes.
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
var _dt := 0.0
var _scores := [0.0, 0.0, 0.0, 0.0]     # the score showing in each seat, rolling up to the real one
var _worth := 0.0                       # the episode value showing ...
var _worth_to := -1                     # ... and where it is going; -1 while that tile shows words
var _dots := [0, 0, 0, 0]               # dots showing in each seat
var _george := [false, false, false, false, false, false]
var _spelled := 0
var _locks := ""                        # the locks when last looked
var _extra := ""                        # "player:lit:count" of the extra ball when last looked
var _clock := -1
var _seat := 0
var _intro := false     # the intro is playing
var _homes := {}        # where each piece of the HUD lives, for the fanfare to bring it back to
var _fly: Tween
const PIECES := {"George": Vector2(-1, 0), "Now": Vector2(1, 0), "Goal": Vector2(1, 0), "Worth": Vector2(1, 0), "Bar": Vector2(0, 1)}   # and the side each flies in from
var _trophies := ""     # "player:trophies won this game" when last looked
var _skills := ""       # "player:skill shots made" when last looked
var _supers := ""       # "player:supers started" when last looked
var _warned := ""       # "player:tilt warnings" when last looked
var _tilted := false    # the television is showing TILT
var _super_rows: Array = []     # the supers in the left panel: {row, name, worth, fill, most, on}
var _together: Label = null     # "DOUBLE RIP  3X" under them
var _times := 100               # the episode's multiplier, in percent, when last looked
var _card_tween: Tween


func _ready() -> void:
	_panel()
	$View/TV/Clip.show_clip(["idle"])
	$View/TV/Card.visible = false
	$View/TV/Menu.visible = false
	_seats(1, 1)


func _process(delta: float) -> void:
	_time += delta
	_dt = delta
	_since += delta
	if _worth_to >= 0:                               # the episode value rolls up to what it is worth now
		_worth = _roll(_worth, float(_worth_to), delta)
		$View/Worth/Main.text = _commas(int(round(_worth)))
		$View/Worth/Main.add_theme_font_size_override("font_size", _fit($View/Worth/Main, 50, 0.0))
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
				if d > _dots[n - 1] and _dots[n - 1] < 8:        # a new dot: an episode just won
					_pop(dot, 3.0, 0.8)
					_ring(dot, Color.html(done[d - 1]))
		_dots[n - 1] = done.size()
		if in_game:
			_scores[n - 1] = _roll(_scores[n - 1], float(int(MPF.game.players[n - 1].get("score", 0))), _dt)
			score.text = _commas(int(round(_scores[n - 1])))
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
	if _up != _seat:                                 # the turn passes: that player's screen jumps
		if _seat != 0:
			_pop($View/Bar.get_node("P%d" % _up), 1.12, 0.6)
		_seat = _up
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
		if _worth_to < 0 or title != _title:         # a new episode: its value starts where it is
			_worth = float(value)
		elif value > _worth_to:                      # a shot built it: the points float up off the tile
			_float("+" + _commas(value - _worth_to), $View/Worth, Color(1.0, 0.86, 0.3))
			_pop($View/Worth/Main, 1.16, 0.45)
		elif value < _worth_to:                      # it was cut: the tile shakes
			_shake($View/Worth)
		_worth_to = value
		_title = title
		var stage := str(p.get("episode_stage_title", ""))
		var goal := str(p.get("episode_goal", ""))
		var stage_of := "STAGE %d OF %d" % [int(p.get("episode_stage", 0)), int(p.get("episode_stages", 0))]
		var left := int(p.get("episode_time", -1))
		$View/Now/Head.text = "NOW SHOWING"
		$View/Now/Clock.text = "0:%02d" % left if left >= 0 else ""
		if left != _clock:                           # the last five seconds tick, bigger and red
			var late: bool = left >= 0 and left <= 5
			$View/Now/Clock.add_theme_color_override("font_color", Color(0.95, 0.38, 0.35) if late else Color(1.0, 0.58, 0.2))
			if late:
				_pop($View/Now/Clock, 1.7, 0.5)
			_clock = left
		_swap($View/Now/Main, title.capitalize())
		_swap($View/Now/Sub, "%s\n%s" % [stage_of, stage])
		$View/Goal/Head.text = "GOAL"
		_swap($View/Goal/Main, goal)
		$View/Worth/Head.text = "EPISODE VALUE"
		_swap($View/Worth/Sub, str(p.get("episode_stat", "")))
		$View/TV/Clip.show_clip(["%s/%s" % [_slug(title), _slug(stage)], "%s/episode" % _slug(title), "idle"])
		if stage != _said:
			_said = stage
			_card(stage_of, stage, goal)
	else:
		$View/Now/Head.text = "NOW SHOWING"
		$View/Now/Clock.text = ""
		_worth_to = -1
		_swap($View/Now/Main, "Episode is lit!" if ready else "Station break")
		_swap($View/Now/Sub, "" if ready else "NO EPISODE ON THE AIR")
		$View/Goal/Head.text = "SHOOT"
		_swap($View/Goal/Main, "THE SCOOP TO START THE EPISODE" if ready else "THE SIX TARGETS TO SPELL GEORGE")
		$View/Worth/Head.text = "COMING UP"
		var coming := str(p.get("episode_next", ""))
		$View/Worth/Main.text = coming if coming != "" else "A NEW EPISODE"
		$View/Worth/Main.add_theme_font_size_override("font_size", _fit($View/Worth/Main, 50, 0.0))
		_swap($View/Worth/Sub, "")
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
		if lit and not _george[n - 1]:               # a letter hit: its button jumps and throws a ring
			_pop(button, 1.5, 0.6)
			_ring(button, CREAM)
		_george[n - 1] = lit
	if _spelled == 5 and spelled == 6:               # all six: the row does a wave
		for n in range(1, 7):
			var each: Control = $View/George/Buttons.get_node("B%d" % n)
			each.pivot_offset = each.size / 2.0
			var wave := create_tween()
			wave.tween_interval(0.07 * n)
			wave.tween_property(each, "scale", Vector2.ONE * 1.45, 0.12).set_trans(Tween.TRANS_SINE)
			wave.tween_property(each, "scale", Vector2.ONE, 0.5).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	_spelled = spelled
	var times := int(p.get("episode_x", 100))        # what the lit letters make the running episode pay
	var hint := "EPISODE PAYS  %.1fX" % (times / 100.0) if times > 100 else "EACH LETTER: EPISODE PAYS +0.1X"
	if times > _times:
		_float("%.1fX" % (times / 100.0), $View/George/Hint, Color(1.0, 0.58, 0.2), 44)
	_times = times

	# skill shots: on for a few seconds after the launch
	if int(p.get("skill_on", 0)) == 1:
		var lane: String = ["LEFT", "MIDDLE", "RIGHT"][clampi(int(p.get("skill_lane", 0)), 0, 2)]
		hint = "SKILL SHOT: THE %s TOP LANE\nFLIPPERS MOVE IT  -  RAMP FOR THE SUPER" % lane
	_swap($View/George/Hint, hint)
	_locks_and_extra(p)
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
	var supers := "%d:%d" % [_up, int(p.get("super_count", 0))]                # a super started: say so
	if _supers != "" and supers != _supers and supers.get_slice(":", 0) == _supers.get_slice(":", 0):
		var began := str(p.get("super_last", "")).split("|")
		if began.size() == 2:
			_card("EVERY ONE IS WORTH", began[0], began[1])
	_supers = supers
	_tilt(p)
	_strip(str(p.get("supers", "")), str(p.get("super_together", "")))
	if int(p.get("coop", 0)) == 1:                   # one season for the whole table
		$View/Now/Head.text = "NOW SHOWING  -  CO-OP"
	elif int(p.get("challenge", 0)) == 1:            # one mode, one ball
		$View/Now/Head.text = "NOW SHOWING  -  CHALLENGE"


## Ball locks, and the extra ball. A dome for each place a ball can be locked: lit while one is there. Under
## them, what to do: lock more, or (with nothing to lock yet) what the next multiball still needs. The
## extra ball takes that line while it is lit.
func _locks_and_extra(p: Dictionary) -> void:
	var state := str(p.get("locks_state", ""))
	var kept := [false, false]
	var was := [false, false]
	var bits := state.split(",", false)
	var before := _locks.split(",", false)
	for n in range(2):
		var lock: Control = $View/George/Locks.get_node("L%d" % (n + 1))
		if n < bits.size():
			lock.get_node("Name").text = bits[n].get_slice(":", 0).to_upper()
			kept[n] = bits[n].get_slice(":", 1) == "1"
		if n < before.size():
			was[n] = before[n].get_slice(":", 1) == "1"
		lock.get_node("Dome").modulate = Color(1, 1, 1) if kept[n] else BUTTON_OFF
		lock.get_node("Name").add_theme_color_override("font_color", CREAM if kept[n] else DIM_TEXT)
		if state != _locks:
			if kept[n] and not was[n]:               # a ball locked: the dome drops in and rings
				lock.pivot_offset = lock.size / 2.0
				lock.position.y = -30.0
				var drop := create_tween()
				drop.tween_property(lock, "position:y", 30.0, 0.5).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
				_pop(lock.get_node("Dome"), 1.7, 0.7)
				_ring(lock, Color(1.0, 0.86, 0.3))
				_float("LOCKED!", lock, Color(1.0, 0.86, 0.3), 40)
			elif was[n] and not kept[n] and state != "":    # a lock lost
				_shake(lock)
	_locks = state
	var need := int(p.get("locks_need", 0)) - int(kept[0]) - int(kept[1])
	var note := str(p.get("locks_note", ""))
	var lit: bool = int(p.get("extra_lit", 0)) == 1
	if lit:
		note = "EXTRA BALL IS LIT\nTHE LOWER LEFT TARGET"
	elif state != "":
		note = "LOCK %d MORE TO START THE MULTIBALL" % need if need > 0 else "LOCKED: HERE THEY COME"
	_swap($View/George/Locks/Note, note)
	$View/George/Locks/Note.add_theme_color_override("font_color",
			Color(1.0, 0.86, 0.3).lerp(CREAM, 0.5 + 0.5 * sin(_time * 7.0)) if lit else CREAM)
	var extra := "%d:%d:%d" % [_up, int(lit), int(p.get("extra_count", 0))]
	if _extra != "" and extra != _extra and extra.get_slice(":", 0) == _extra.get_slice(":", 0):
		if int(extra.get_slice(":", 2)) > int(_extra.get_slice(":", 2)):
			_card("JET AGAIN", "EXTRA BALL", "YOU SHOOT AGAIN")
		elif lit:
			_card("TWO EPISODES WON" if int(p.get("episodes_won", 0)) < 6 else "SIX EPISODES WON", "EXTRA BALL IS LIT", "SHOOT THE LOWER LEFT TARGET")
	_extra = extra


# ---- how things move ----
## A number on its way to what it should be: most of the way each moment, so big jumps roll and small ones snap.
func _roll(shown: float, to: float, delta: float) -> float:
	if absf(to - shown) < maxf(1.0, absf(to) * 0.0004):
		return to
	return lerpf(shown, to, minf(1.0, delta * 9.0))


## A jump: at once bigger, then springing back.
func _pop(node: Control, size: float = 1.3, seconds: float = 0.5) -> void:
	node.pivot_offset = node.size / 2.0
	node.scale = Vector2.ONE * size
	create_tween().tween_property(node, "scale", Vector2.ONE, seconds).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


## New words: the old slide out to the left, the new arrive from the right.
func _swap(label: Label, words: String) -> void:
	if str(label.get_meta("to", label.text)) == words:
		return
	label.set_meta("to", words)
	if not label.has_meta("home"):
		label.set_meta("home", label.position.x)
	var home: float = label.get_meta("home")
	if label.has_meta("move"):
		var old: Tween = label.get_meta("move")
		if old and old.is_valid():
			old.kill()
	var move := create_tween()
	move.tween_property(label, "modulate:a", 0.0, 0.1)
	move.parallel().tween_property(label, "position:x", home - 28.0, 0.1)
	move.tween_callback(func() -> void:
		label.text = words
		label.position.x = home + 28.0)
	move.tween_property(label, "modulate:a", 1.0, 0.18)
	move.parallel().tween_property(label, "position:x", home, 0.26).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	label.set_meta("move", move)


## Words that rise off something and fade: points earned, a lock made.
func _float(words: String, over: Control, color: Color, size: int = 38) -> void:
	var label := Label.new()
	label.text = words
	label.add_theme_font_override("font", $View/Worth/Main.get_theme_font("font"))
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_outline_color", NAVY)
	label.add_theme_constant_override("outline_size", 10)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.size = Vector2(520, 60)
	label.z_index = 40
	var middle: Vector2 = over.global_position - $View.global_position + over.size / 2.0
	label.position = middle - Vector2(260, 20)
	label.pivot_offset = label.size / 2.0
	label.scale = Vector2.ONE * 0.5
	$View.add_child(label)
	var rise := create_tween().set_parallel(true)
	rise.tween_property(label, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	rise.tween_property(label, "position:y", label.position.y - 110.0, 1.1).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	rise.tween_property(label, "modulate:a", 0.0, 0.4).set_delay(0.7)
	rise.chain().tween_callback(label.queue_free)


## A starburst that opens out from something and fades.
func _ring(over: Control, color: Color) -> void:
	var ring := TextureRect.new()
	ring.texture = load("res://art/burst.png")
	ring.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ring.size = Vector2(200, 200)
	ring.pivot_offset = ring.size / 2.0
	ring.position = over.global_position - $View.global_position + over.size / 2.0 - ring.size / 2.0
	ring.modulate = color
	ring.scale = Vector2.ONE * 0.3
	ring.z_index = 39
	ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	$View.add_child(ring)
	var open := create_tween().set_parallel(true)
	open.tween_property(ring, "scale", Vector2.ONE * 1.7, 0.55).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	open.tween_property(ring, "rotation", 0.9, 0.55)
	open.tween_property(ring, "modulate:a", 0.0, 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	open.chain().tween_callback(ring.queue_free)


## A quick side-to-side: something was lost.
func _shake(node: Control) -> void:
	if not node.has_meta("rest"):
		node.set_meta("rest", node.position.x)
	var rest: float = node.get_meta("rest")
	var shake := create_tween()
	for push in [14.0, -12.0, 9.0, -6.0, 3.0, 0.0]:
		shake.tween_property(node, "position:x", rest + push, 0.045)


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


## The tilt bob. A warning takes the television for a moment: its clip, and how many are left. A tilt keeps
## it, with TILT across the picture, until the next ball.
func _tilt(p: Dictionary) -> void:
	var tilted := int(p.get("tilted", 0)) == 1
	var warned := "%d:%d" % [_up, int(p.get("tilt_warnings", 0))]
	var card: Control = $View/TV/Card
	if tilted and not _tilted:
		if _card_tween:
			_card_tween.kill()
		$View/TV/Clip.interrupt(["tilt", "tilt_warning"], -1.0)
		card.get_node("Top").text = "NO BONUS FOR THIS BALL"
		card.get_node("Big").text = "TILT"
		card.get_node("Big").add_theme_font_size_override("font_size", 150)
		card.get_node("Bottom").text = ""
		card.visible = true
		card.modulate.a = 1.0
		_shake($View/TV)
	elif _tilted and not tilted:
		$View/TV/Clip.release()
		card.visible = false
	elif not tilted and _warned != "" and warned != _warned and warned.get_slice(":", 0) == _warned.get_slice(":", 0) \
			and int(p.get("tilt_warnings", 0)) > 0:
		var left := 3 - int(p.get("tilt_warnings", 0))
		$View/TV/Clip.interrupt(["tilt_warning"], CARD_SECONDS + 0.4)
		_card("EASY!", "WARNING", "ONE MORE AND IT TILTS" if left <= 1 else "%d MORE AND IT TILTS" % left)
		_shake($View/TV)
	_tilted = tilted
	_warned = warned


## The left panel as it is used now: the six GEORGE buttons in one small row with the episode's multiplier
## under them, then a row for each super. Laid out here over the scene's own nodes.
func _panel() -> void:
	var buttons: Control = $View/George/Buttons
	buttons.scale = Vector2(0.5, 0.5)                     # six in a row where three were
	buttons.position.y = 132.0
	for n in range(1, 7):
		buttons.get_node("B%d" % n).position = Vector2(130.0 * (n - 1), 0.0)
	var hint: Label = $View/George/Hint
	hint.position.y = 208.0
	hint.size.y = 56.0
	var font := hint.get_theme_font("font")
	var head := Label.new()
	head.text = "SUPERS"
	head.add_theme_font_override("font", font)
	head.add_theme_font_size_override("font_size", 21)
	head.add_theme_color_override("font_color", TEAL)
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.position = Vector2(49.0, 272.0)
	head.size = Vector2(390.0, 28.0)
	$View/George.add_child(head)
	for n in range(3):
		var row := Control.new()
		row.position = Vector2(49.0, 312.0 + 46.0 * n)
		row.size = Vector2(390.0, 40.0)
		var title := Label.new()
		title.add_theme_font_override("font", font)
		title.add_theme_font_size_override("font_size", 20)
		title.size = Vector2(390.0, 24.0)
		var worth := Label.new()
		worth.add_theme_font_override("font", font)
		worth.add_theme_font_size_override("font_size", 20)
		worth.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		worth.size = Vector2(390.0, 24.0)
		var back := ColorRect.new()
		back.color = Color(0.12, 0.18, 0.4)
		back.position = Vector2(0.0, 28.0)
		back.size = Vector2(390.0, 8.0)
		var fill := ColorRect.new()
		fill.position = back.position
		fill.size = Vector2(0.0, 8.0)
		row.add_child(title)
		row.add_child(worth)
		row.add_child(back)
		row.add_child(fill)
		$View/George.add_child(row)
		_super_rows.append({"row": row, "name": title, "worth": worth, "fill": fill, "most": 1, "on": false})
	_together = Label.new()
	_together.add_theme_font_override("font", font)
	_together.add_theme_font_size_override("font_size", 22)
	_together.add_theme_color_override("font_color", Color(1.0, 0.58, 0.2))
	_together.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_together.position = Vector2(49.0, 452.0)
	_together.size = Vector2(390.0, 28.0)
	$View/George.add_child(_together)


## The supers, in the left panel: what has been hit of what it takes, as a bar filling; a running one in gold,
## its bar running down with its clock. Under them, what both spinners going at once is worth.
func _strip(state: String, together: String) -> void:
	var entries := state.split(";", false)
	for n in range(_super_rows.size()):
		var row: Dictionary = _super_rows[n]
		var f := entries[n].split("|") if n < entries.size() else PackedStringArray()
		row["row"].visible = f.size() == 5
		if f.size() != 5:
			continue
		var left := int(f[4])
		var running := left > 0
		if running:
			row["most"] = max(int(row["most"]), left)
			row["name"].text = "%s  10X" % f[0]
			row["worth"].text = "0:%02d" % left
			row["fill"].size.x = 390.0 * left / float(row["most"])
		else:
			row["most"] = 1
			row["name"].text = f[1]
			row["worth"].text = "%d / %d" % [int(f[2]), int(f[3])]
			row["fill"].size.x = 390.0 * clampf(int(f[2]) / float(max(1, int(f[3]))), 0.0, 1.0)
		var color := GLASS_UP if running else CREAM
		row["name"].add_theme_color_override("font_color", color)
		row["worth"].add_theme_color_override("font_color", color if running else DIM_TEXT)
		row["fill"].color = GLASS_UP if running else TEAL
		if running and not row["on"]:                    # it has just started: the row jumps
			row["row"].pivot_offset = row["row"].size / 2.0
			_pop(row["row"], 1.12, 0.6)
		row["on"] = running
	if together != _together.text:
		_together.text = together
		if together != "":
			_together.pivot_offset = _together.size / 2.0
			_pop(_together, 1.25, 0.4)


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
