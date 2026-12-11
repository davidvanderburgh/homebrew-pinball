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
## A combo waiting to be made puts a meter across the foot of the picture (`_combo_read`), and while a
## super runs the whole display floats in that super's own light (slides/warp.gd).
## It reads MPF ten times a second.

const Traffic := preload("res://slides/traffic.gd")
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
var _times_label: Label = null  # "EPISODE PAYS 1.3X" under the GEORGE buttons
var _mysteries := ""            # "player:mysteries collected" when last looked
var _reel: PackedStringArray = []       # the names the mystery spins through
var _reel_end: PackedStringArray = []   # and the award it lands on: name, line
var _coop_badge: Panel = null    # the sign a co-op game wears
var _coop_words: Label = null
var _reel_at := -1.0            # seconds into the spin, or -1 when there is none
var _slot: Control = null       # the slot machine's reel, over the television's picture
var _slot_rows: Array = []      # the seven names on show
var _slot_line: Label = null    # the award's own line, once it has landed
var _strip_names: Array = []    # the whole strip for this spin
var _landed := false
var _video: Control = null      # the video mode, over the television's picture
var _fx := {}                   # panel name: its flash, glint, heading tab and lamps (see _dress)
var _accent := TEAL             # the running episode's colour, or teal between episodes
var _together: Label = null     # "DOUBLE RIP  3X" under them
var _times := 100               # the episode's multiplier, in percent, when last looked
var _card_tween: Tween
var _warp: Control = null       # what the display does while a super runs (slides/warp.gd)
var _party: Control = null      # confetti and fireworks for an episode won (slides/party.gd)
var _shatter: Control = null    # the glass breaking on a tilt (slides/shatter.gd)
var _storm: Control = null      # lightning and a shake for a tilt warning (slides/storm.gd)
var _super_on := false          # a super is running
var _super_count := 0           # how many
var _super_tint := GLASS_UP     # in this colour
var _combo: Panel = null        # the combo meter, across the foot of the television's picture
var _combo_big: Label = null    # "3X NEXT SHOT"
var _combo_small: Label = null  # "2 WAY COMBO"
var _combo_bar: ColorRect = null
var _combo_out: Tween = null    # the meter fading away
var _combo_serial := -1         # which run of the clock the bar is showing
var _combo_left := 0.0          # seconds of it left
var _combo_seconds := 5.0
var _combos := ""               # "player:combos made" when last looked
const JET := Color(0.3, 0.82, 1.0)      # the J-E-T letters' own blue
var _jet_row: Control = null    # the left panel's J-E-T letters and the bonus multiplier
var _jet_letters: Array = []
var _jet_lit := [false, false, false]
var _bonus_label: Label = null
var _bonus_x := 1               # the bonus multiplier when last looked
var _jet_sets := ""             # "player:J-E-T sets made" when last looked


func _ready() -> void:
	_panel()
	_dress()
	_combo_build()
	Traffic.new().start($View, [[0.0, 54.0, 0.55], [244.0, 262.0, 0.15], [508.0, 528.0, 0.15], [786.0, 806.0, 0.15]], 22.0, 58.0)       # where sky shows between the panels
	$View/TV/Clip.show_clip(["idle"])
	$View/TV/Card.visible = false
	$View/TV/Menu.visible = false
	_warp = preload("res://slides/warp.gd").new()
	_warp.start($View)
	_party = preload("res://slides/party.gd").new()
	_party.start($View)
	_shatter = preload("res://slides/shatter.gd").new()
	_shatter.start($View, $View/TV/Card/Top.get_theme_font("font"))
	_storm = preload("res://slides/storm.gd").new()
	_storm.start($View)
	_seats(1, 1)


func _process(delta: float) -> void:
	_time += delta
	_dt = delta
	_dress_tick(delta)
	_reel_tick(delta)
	_combo_tick(delta)
	_warp.extra = _storm.offset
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
		_super_on = false
		_warp.run({})
		_shatter.mend()
		_combo.visible = false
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
		_celebrate()
		_said = ""
	_won = won
	if in_episode:
		_value = value
		var title := str(p.get("episode_title", ""))
		if _worth_to < 0 or title != _title:         # a new episode: its value starts where it is
			_worth = float(value)
		elif value > _worth_to:                      # a shot built it: the points float up off the tile
			_event("Worth", 0.45, GLASS_UP)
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
		var tint := str(p.get("episode_color", ""))
		_accent = Color.html(tint) if tint.length() == 6 else TEAL
		if _swap($View/Now/Main, title.capitalize()):
			_event_all(1.2)                           # a new episode: every panel says so
		if _swap($View/Now/Sub, "%s\n%s" % [stage_of, stage]):
			_event("Now", 0.8)
		$View/Goal/Head.text = "GOAL"
		if _swap($View/Goal/Main, goal):
			_event("Goal", 0.7)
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
		_accent = TEAL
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
			_event("George", 0.6, GLASS_UP)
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
	_times_label.text = "EPISODE PAYS  %.1fX" % (times / 100.0)
	_times_label.add_theme_color_override("font_color", GLASS_UP if times > 100 else DIM_TEXT)
	if times > _times:
		_times_label.pivot_offset = _times_label.size / 2.0
		_pop(_times_label, 1.3, 0.5)
		_float("+0.1X", _times_label, Color(1.0, 0.58, 0.2), 40)
	_times = times

	# skill shots: on for a few seconds after the launch. Their two lines take the multiplier's place meanwhile
	var skill_on := int(p.get("skill_on", 0)) == 1
	if skill_on:
		var lane: String = ["LEFT", "MIDDLE", "RIGHT"][clampi(int(p.get("skill_lane", 0)), 0, 2)]
		$View/George/Hint.text = "SKILL SHOT: THE %s TOP LANE\nFLIPPERS MOVE IT  -  RAMP FOR THE SUPER" % lane
		var hint: Label = $View/George/Hint              # as big as lets its longer line fit the panel
		var hint_font := hint.get_theme_font("font")
		var hint_size := 19
		for line in hint.text.split("\n"):
			while hint_size > 12 and hint_font.get_string_size(line, HORIZONTAL_ALIGNMENT_LEFT, -1, hint_size).x > WIDE:
				hint_size -= 1
		hint.add_theme_font_size_override("font_size", hint_size)
	$View/George/Hint.visible = skill_on
	_times_label.visible = not skill_on
	_jet_row.visible = not skill_on
	_jet(p)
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
			_event_all(1.6, GLASS_UP)
	_supers = supers
	_tilt(p)
	var news := str(p.get("super_together", ""))          # one line under the supers: whichever of these is going on
	if news == "" and int(p.get("score_x", 1)) > 1:
		news = "%dX EVERYTHING  0:%02d" % [int(p.get("score_x", 1)), int(p.get("score_x_left", 0))]
	if news == "" and int(p.get("mystery_lit", 0)) == 1:
		news = "MYSTERY IS LIT: THE SAUCER"
	_strip(str(p.get("supers", "")), news)
	_mystery(p)
	_combo_read(p)
	# a super is running: the whole display goes somewhere else (slides/warp.gd), gentler over a video mode
	var tints: Array = []
	var looks := {}                                  # look: colour, of each one running; their looks add up
	for one in str(p.get("supers", "")).split(";", false):
		var f := one.split("|")
		if f.size() >= 7 and int(f[4]) > 0 and f[5].length() == 6 and not (f.size() > 7 and f[7] == "1"):
			tints.append(Color.html(f[5]))
			looks[f[6]] = Color.html(f[5])
	var going: bool = not tints.is_empty() and not counting and asking == ""
	if going and tints.size() > _super_count:        # one begins: every panel throws a ring in its colour
		for name in ["George", "Now", "Goal", "Worth"]:
			_ring($View.get_node(name), tints[tints.size() - 1])
	_super_count = tints.size() if going else 0
	_super_on = going
	if going:
		_super_tint = tints[int(_time / 2.4) % tints.size()]
	_warp.run(looks if going else {}, 0.4 if int(p.get("video_on", 0)) == 1 else 1.0)
	_coop_sign(int(p.get("coop", 0)) == 1)
	if int(p.get("coop", 0)) == 1:                   # one season for the whole table
		$View/Now/Head.text = "NOW SHOWING  -  CO-OP"
	elif int(p.get("challenge", 0)) == 1:            # one mode, one ball
		$View/Now/Head.text = "NOW SHOWING  -  CHALLENGE"


## An episode is won: a ring of its colour opens across the display with rays behind it, the television
## jumps and rocks, every panel throws a ring, and the confetti and fireworks go up (slides/party.gd).
func _celebrate() -> void:
	var color := _accent
	_warp.pulse(color, 3.5)
	_party.win(color)
	for name in ["George", "Now", "Goal", "Worth"]:
		_ring($View.get_node(name), color)
	_event_all(2.5, color)
	var tv: Control = $View/TV
	if _fly == null or not _fly.is_valid():          # not during the opening, which is moving the television itself
		tv.pivot_offset = tv.size / 2.0
		var jump := create_tween()
		jump.tween_property(tv, "scale", Vector2.ONE * 1.07, 0.12).set_trans(Tween.TRANS_SINE)
		jump.parallel().tween_property(tv, "rotation", 0.035, 0.12)
		jump.tween_property(tv, "rotation", -0.03, 0.16)
		jump.tween_property(tv, "rotation", 0.0, 0.7).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
		jump.parallel().tween_property(tv, "scale", Vector2.ONE, 0.7).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	var seat: Control = $View/Bar.get_node("P%d" % _up)
	_pop(seat, 1.15, 0.8)


## J-E-T, the three top lanes. The left panel shows the letters made so far and the bonus multiplier. All
## three made: the letters slam onto the television one after another, the new multiplier lands under them,
## and they fly off to the panel's own line, which jumps.
func _jet(p: Dictionary) -> void:
	var lit := str(p.get("top_lanes_lit", "0,0,0")).split(",")
	for n in range(3):
		var on: bool = n < lit.size() and lit[n] == "1"
		var letter: Label = _jet_letters[n]
		letter.add_theme_color_override("font_color", JET if on else BUTTON_OFF)
		if on and not _jet_lit[n] and _jet_sets != "":
			_pop(letter, 1.7, 0.5)
			_ring(letter, JET)
		_jet_lit[n] = on
	var x := clampi(int(p.get("bonus_x", 1)), 1, 6)
	_bonus_label.text = "BONUS  %dX" % x
	_bonus_label.add_theme_color_override("font_color", GLASS_UP if x > 1 else DIM_TEXT)
	var sets := "%d:%d" % [_up, int(p.get("top_lanes_sets", 0))]
	var same: bool = _jet_sets != "" and sets.get_slice(":", 0) == _jet_sets.get_slice(":", 0)
	if same and sets != _jet_sets and not _tilted and not _intro:
		_jet_show(x)
	elif same and x > _bonus_x:                      # raised some other way: the line jumps
		_pop(_bonus_label, 1.3, 0.5)
		_float("+%dX" % (x - _bonus_x), _bonus_label, GLASS_UP, 40)
	_jet_sets = sets
	_bonus_x = x


func _jet_show(x: int) -> void:
	var tv: Control = $View/TV
	var middle: Vector2 = tv.global_position - $View.global_position + tv.size / 2.0
	var home: Vector2 = _bonus_label.global_position - $View.global_position + _bonus_label.size / 2.0
	var font: Font = $View/Worth/Main.get_theme_font("font")
	_warp.pulse(JET, 1.8)
	_event_all(1.6, JET)
	var show := create_tween().set_parallel(true)
	for n in range(3):
		var letter := Label.new()
		letter.text = "JET"[n]
		letter.add_theme_font_override("font", font)
		letter.add_theme_font_size_override("font_size", 300)
		letter.add_theme_color_override("font_color", JET)
		letter.add_theme_color_override("font_outline_color", NAVY)
		letter.add_theme_constant_override("outline_size", 34)
		letter.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		letter.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		letter.size = Vector2(280, 340)
		letter.pivot_offset = letter.size / 2.0
		letter.position = middle + Vector2(270.0 * (n - 1), -90.0) - letter.size / 2.0
		letter.z_index = 45
		letter.mouse_filter = Control.MOUSE_FILTER_IGNORE
		letter.scale = Vector2.ONE * 5.0
		letter.rotation = 0.5 * (n - 1)
		letter.modulate.a = 0.0
		$View.add_child(letter)
		var at := 0.16 * n
		show.tween_property(letter, "modulate:a", 1.0, 0.1).set_delay(at)             # each slams down in turn
		show.tween_property(letter, "scale", Vector2.ONE, 0.28).set_delay(at).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		show.tween_property(letter, "rotation", 0.0, 0.28).set_delay(at)
		show.tween_callback(func() -> void:
			_ring(letter, JET)
			_ring(letter, CREAM)).set_delay(at + 0.24)
		show.tween_property(letter, "position:y", letter.position.y - 26.0, 0.18).set_delay(0.8 + 0.07 * n).set_trans(Tween.TRANS_SINE)     # a little wave
		show.tween_property(letter, "position:y", letter.position.y, 0.4).set_delay(0.98 + 0.07 * n).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
		var away := 1.9 + 0.08 * n                                                     # then off to the panel's line
		show.tween_property(letter, "position", home - letter.size / 2.0, 0.42).set_delay(away).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		show.tween_property(letter, "scale", Vector2.ONE * 0.1, 0.42).set_delay(away).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		show.tween_property(letter, "rotation", TAU, 0.42).set_delay(away)
		show.tween_callback(letter.queue_free).set_delay(away + 0.43)
	var words := Label.new()
	words.text = "BONUS  %dX" % x
	words.add_theme_font_override("font", font)
	words.add_theme_font_size_override("font_size", 130)
	words.add_theme_color_override("font_color", GLASS_UP)
	words.add_theme_color_override("font_outline_color", NAVY)
	words.add_theme_constant_override("outline_size", 22)
	words.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	words.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	words.size = Vector2(1000, 170)
	words.pivot_offset = words.size / 2.0
	words.position = middle + Vector2(0.0, 150.0) - words.size / 2.0
	words.z_index = 45
	words.mouse_filter = Control.MOUSE_FILTER_IGNORE
	words.scale = Vector2.ZERO
	$View.add_child(words)
	show.tween_property(words, "scale", Vector2.ONE, 0.6).set_delay(0.6).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	show.tween_property(words, "modulate:a", 0.0, 0.3).set_delay(1.9)
	show.tween_callback(words.queue_free).set_delay(2.25)
	show.tween_callback(func() -> void:
		_pop(_bonus_label, 1.6, 0.7)
		_ring(_bonus_label, GLASS_UP)
		_event("George", 0.8, GLASS_UP)).set_delay(2.4)


## A co-op game says so: a gold sign over the television, with the whole table's score.
func _coop_sign(on: bool) -> void:
	if _coop_badge == null:
		if not on:
			return
		_coop_badge = Panel.new()
		var look := StyleBoxFlat.new()
		look.bg_color = Color(1.0, 0.86, 0.3)
		look.set_corner_radius_all(24)
		look.set_border_width_all(4)
		look.border_color = NAVY
		_coop_badge.add_theme_stylebox_override("panel", look)
		_coop_badge.size = Vector2(520.0, 50.0)
		_coop_badge.position = Vector2(960.0 - 260.0, 6.0)
		_coop_badge.pivot_offset = _coop_badge.size / 2.0
		$View.add_child(_coop_badge)
		_coop_words = Label.new()
		_coop_words.add_theme_font_override("font", $View/TV/Card/Top.get_theme_font("font"))
		_coop_words.add_theme_font_size_override("font_size", 30)
		_coop_words.add_theme_color_override("font_color", NAVY)
		_coop_words.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_coop_words.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_coop_words.size = _coop_badge.size
		_coop_badge.add_child(_coop_words)
		_pop(_coop_badge, 1.3, 0.6)
	_coop_badge.visible = on
	if on:
		var team := 0
		for player in MPF.game.players:
			team += int(player.get("score", 0))
		_coop_words.text = "CO-OP   -   TEAM  %s" % _commas(team)


## Ball locks, and the extra ball. A dome for each place a ball can be locked: lit while one is there. Under
## them, what to do: lock more, or (with nothing to lock yet) what the next multiball still needs. The
## extra ball takes that line while it is lit.
func _locks_and_extra(p: Dictionary) -> void:
	var made := int(p.get("locks_made", 0))           # balls locked at the scoop, toward the multiball
	var need := int(p.get("locks_need", 3))
	var seen := "%d:%d" % [_up, made]
	var more: bool = _locks != "" and seen.get_slice(":", 0) == _locks.get_slice(":", 0) and made > int(_locks.get_slice(":", 1))
	for n in range(3):
		var lock: Control = $View/George/Locks.get_node("L%d" % (n + 1))
		lock.visible = n < need
		var kept := n < made
		lock.get_node("Dome").modulate = Color(1, 1, 1) if kept else BUTTON_OFF
		lock.get_node("Name").add_theme_color_override("font_color", CREAM if kept else DIM_TEXT)
		if more and n == made - 1:                   # a ball locked: its dome drops in and rings
			lock.pivot_offset = lock.size / 2.0
			lock.position.y = LOCK_Y - 60.0
			var drop := create_tween()
			drop.tween_property(lock, "position:y", LOCK_Y, 0.5).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
			_pop(lock.get_node("Dome"), 1.7, 0.7)
			_ring(lock, Color(1.0, 0.86, 0.3))
			_float("LOCKED!", lock, Color(1.0, 0.86, 0.3), 40)
			_event("George", 1.0, GLASS_UP)
	_locks = seen
	var note := str(p.get("locks_note", ""))
	var lit: bool = int(p.get("extra_lit", 0)) == 1
	if lit:
		note = "EXTRA BALL IS LIT\nTHE LOWER LEFT TARGET"
	elif made >= need and need > 0 and int(_time * 2.5) % 2 == 0:
		$View/George/Locks/Head.add_theme_color_override("font_color", GLASS_UP)      # all locked: the heading blinks
	if not (made >= need and need > 0 and int(_time * 2.5) % 2 == 0):
		$View/George/Locks/Head.add_theme_color_override("font_color", TEAL)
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
func _swap(label: Label, words: String) -> bool:
	if str(label.get_meta("to", label.text)) == words:
		return false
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
	return true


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
		# the storm breaks, and half a second into it the glass goes
		_storm.strike(1.0, 1.6)
		var blow := create_tween()
		blow.tween_interval(0.5)
		blow.tween_callback(func() -> void:
			if _tilted:
				_shatter.smash($View/TV.position + $View/TV.size / 2.0 + Vector2(randf_range(-200.0, 200.0), randf_range(-120.0, 120.0)))
				_storm.strike(1.0, 0.5))
	elif _tilted and not tilted:
		$View/TV/Clip.release()
		card.visible = false
		_shatter.mend()
	elif not tilted and _warned != "" and warned != _warned and warned.get_slice(":", 0) == _warned.get_slice(":", 0) \
			and int(p.get("tilt_warnings", 0)) > 0:
		var left := 3 - int(p.get("tilt_warnings", 0))
		$View/TV/Clip.interrupt(["tilt_warning"], CARD_SECONDS + 0.4)
		_card("EASY!", "WARNING", "ONE MORE AND IT TILTS" if left <= 1 else "%d MORE AND IT TILTS" % left)
		_event_all(1.4, Color(1.0, 0.2, 0.15))
		_shake($View/TV)
		var given := int(p.get("tilt_warnings", 0))        # each warning is a worse storm than the last
		_storm.strike(0.4 * given, 0.5 * given, Color(1.0, 0.5, 0.2))
	_tilted = tilted
	_warned = warned


## The left panel as it is used now, top to bottom: the six GEORGE buttons in one row, what they make the
## episode pay, the supers (a row and a bar each), and the ball locks. Laid out here over the scene's own
## nodes, in three blocks with a rule between them. INSET and WIDE keep every line clear of the glass's
## rounded corners.
const INSET := 66.0
const LOCK_Y := 36.0       # where a lock's dome rests in the locks block
const WIDE := 356.0

func _panel() -> void:
	var george: Control = $View/George
	$View/George/Title.position = Vector2(INSET, 74.0)
	$View/George/Title.size = Vector2(WIDE, 56.0)
	$View/George/Title.add_theme_font_size_override("font_size", 31)
	var buttons: Control = $View/George/Buttons
	buttons.scale = Vector2.ONE * (WIDE / 780.0)          # six in a row where three were
	buttons.position = Vector2(INSET, 136.0)
	for n in range(1, 7):
		buttons.get_node("B%d" % n).position = Vector2(130.0 * (n - 1), 0.0)
	var hint: Label = $View/George/Hint                   # only the skill shot's two lines now
	hint.autowrap_mode = TextServer.AUTOWRAP_OFF
	hint.add_theme_font_size_override("font_size", 19)
	hint.position = Vector2(INSET, 214.0)
	hint.size = Vector2(WIDE, 62.0)
	var font := hint.get_theme_font("font")
	_times_label = _line(george, font, 28, GLASS_UP, 208.0, 38.0)
	_jet_row = Control.new()                              # J E T, and what they have made the bonus
	_jet_row.position = Vector2(INSET, 247.0)
	_jet_row.size = Vector2(WIDE, 38.0)
	george.add_child(_jet_row)
	for n in range(3):
		var letter := Label.new()
		letter.text = "JET"[n]
		letter.add_theme_font_override("font", font)
		letter.add_theme_font_size_override("font_size", 30)
		letter.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		letter.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		letter.position = Vector2(10.0 + 40.0 * n, 0.0)
		letter.size = Vector2(36.0, 38.0)
		letter.pivot_offset = letter.size / 2.0
		_jet_row.add_child(letter)
		_jet_letters.append(letter)
	_bonus_label = Label.new()
	_bonus_label.add_theme_font_override("font", font)
	_bonus_label.add_theme_font_size_override("font_size", 28)
	_bonus_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_bonus_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_bonus_label.position = Vector2(140.0, 0.0)
	_bonus_label.size = Vector2(WIDE - 150.0, 38.0)
	_bonus_label.pivot_offset = _bonus_label.size / 2.0
	_jet_row.add_child(_bonus_label)
	_rule(george, 290.0)

	var head := _line(george, font, 26, TEAL, 298.0, 34.0)
	head.text = "SUPERS"
	for n in range(4):
		var row := Control.new()
		row.position = Vector2(INSET, 332.0 + 43.0 * n)
		row.size = Vector2(WIDE, 43.0)
		var title := Label.new()
		title.add_theme_font_override("font", font)
		title.add_theme_font_size_override("font_size", 24)
		title.size = Vector2(WIDE, 30.0)
		var worth := Label.new()
		worth.add_theme_font_override("font", font)
		worth.add_theme_font_size_override("font_size", 24)
		worth.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		worth.size = Vector2(WIDE, 30.0)
		var back := ColorRect.new()
		back.color = Color(0.12, 0.18, 0.4)
		back.position = Vector2(0.0, 34.0)
		back.size = Vector2(WIDE, 9.0)
		var fill := ColorRect.new()
		fill.position = back.position
		fill.size = Vector2(0.0, 9.0)
		row.add_child(title)
		row.add_child(worth)
		row.add_child(back)
		row.add_child(fill)
		george.add_child(row)
		_super_rows.append({"row": row, "name": title, "worth": worth, "fill": fill, "most": 1, "on": false})
	_together = _line(george, font, 22, Color(1.0, 0.58, 0.2), 503.0, 30.0)
	_rule(george, 534.0)

	var locks: Control = $View/George/Locks
	locks.position = Vector2(INSET, 542.0)
	var squeeze := WIDE / 390.0
	$View/George/Locks/Head.add_theme_font_size_override("font_size", 26)
	$View/George/Locks/Head.size = Vector2(WIDE, 34.0)
	var third: Control = $View/George/Locks/L1.duplicate()     # the scene has two; the scoop locks three
	third.name = "L3"
	$View/George/Locks.add_child(third)
	for n in range(3):
		var lock: Control = $View/George/Locks.get_node("L%d" % (n + 1))
		lock.scale = Vector2.ONE * 0.8
		lock.position = Vector2(10.0 + 112.0 * n, LOCK_Y)
		lock.get_node("Name").text = "LOCK %d" % (n + 1)
	$View/George/Locks/Note.position = Vector2(0.0, 142.0)
	$View/George/Locks/Note.size = Vector2(WIDE, 58.0)
	$View/George/Locks/Note.add_theme_font_size_override("font_size", 21)


## One centred line of the left panel's own.
func _line(panel: Control, font: Font, size: int, color: Color, y: float, tall: float) -> Label:
	var label := Label.new()
	label.add_theme_font_override("font", font)
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.position = Vector2(INSET, y)
	label.size = Vector2(WIDE, tall)
	panel.add_child(label)
	return label


## A thin line across the left panel, between its blocks.
func _rule(panel: Control, y: float) -> void:
	var line := ColorRect.new()
	line.color = Color(0.45, 0.9, 0.92, 0.35)
	line.position = Vector2(INSET + 8.0, y)
	line.size = Vector2(WIDE - 16.0, 2.0)
	panel.add_child(line)


## Every panel is dressed the same way, here rather than in the scene:
##   - its lines are moved in from the glass's rounded corners, and its heading gets a tab in the accent colour;
##   - the glass can flash (something on this panel changed) and a glint crosses it now and then;
##   - the two lamps on top of its casing glow, breathing while nothing happens and strobing when something does.
func _dress() -> void:
	var fade := Gradient.new()
	fade.set_color(0, Color(1, 1, 1, 1))
	fade.set_color(1, Color(1, 1, 1, 0))
	var glow := GradientTexture2D.new()
	glow.gradient = fade
	glow.fill = GradientTexture2D.FILL_RADIAL
	glow.fill_from = Vector2(0.5, 0.5)
	glow.fill_to = Vector2(0.5, 0.0)
	glow.width = 128
	glow.height = 128
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	for name in ["Now", "Goal", "Worth"]:                # the right-hand panels: head, big line, small lines
		var panel: Control = $View.get_node(name)
		for child in panel.get_children():
			if child is Label:
				child.position.x = INSET
				child.size.x = WIDE
		panel.get_node("Head").position.y = 68.0
		panel.get_node("Main").position.y = 92.0
		if panel.has_node("Clock"):
			panel.get_node("Clock").position.y = 66.0
		if panel.has_node("Sub"):
			panel.get_node("Sub").position.y = 148.0
			panel.get_node("Sub").size.y = 56.0
			panel.get_node("Main").size.y = 58.0
		else:
			panel.get_node("Main").size.y = 114.0
	for name in ["George", "Now", "Goal", "Worth"]:
		var panel: Control = $View.get_node(name)
		var glass: Control = panel.get_node("Glass")
		var clip := Control.new()                        # what is drawn on the glass, cut off at its edge
		clip.clip_contents = true
		clip.position = glass.position
		clip.size = glass.size
		clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		panel.add_child(clip)
		panel.move_child(clip, glass.get_index() + 1)
		var flash := ColorRect.new()
		flash.size = glass.size
		flash.color = Color(1, 1, 1, 0)
		clip.add_child(flash)
		var glint := ColorRect.new()
		glint.size = Vector2(54.0, glass.size.y * 2.4)
		glint.rotation = 0.36
		glint.color = Color(1, 1, 1, 0.075)
		glint.position = Vector2(-200.0, -40.0)
		clip.add_child(glint)
		var tab: ColorRect = null
		if name != "George":
			tab = ColorRect.new()
			tab.position = Vector2(48.0, 72.0)
			tab.size = Vector2(6.0, 20.0)
			tab.color = TEAL
			panel.add_child(tab)
		var lamps: Array = []
		for x in [56.0, panel.size.x - 57.0]:            # where the casing's two coral lamps are
			var lamp := TextureRect.new()
			lamp.texture = glow
			lamp.material = add
			lamp.size = Vector2(128.0, 128.0)
			lamp.position = Vector2(x - 64.0, 15.0 - 64.0)
			lamp.pivot_offset = Vector2(64.0, 64.0)
			lamp.mouse_filter = Control.MOUSE_FILTER_IGNORE
			panel.add_child(lamp)                        # last: over the casing
			lamps.append(lamp)
		_fx[name] = {"flash": flash, "glint": glint, "tab": tab, "lamps": lamps, "hot": 0.0, "color": Color(1.0, 0.3, 0.2),
					 "next": 2.0 + 2.3 * _fx.size(), "wide": glass.size.x}


## Something happened on a panel: its glass flashes in `color` and its lamps strobe for `seconds`.
func _event(name: String, seconds: float = 0.6, color: Color = Color(0, 0, 0, 0)) -> void:
	if not _fx.has(name):
		return
	var fx: Dictionary = _fx[name]
	var tint := color if color.a > 0.0 else _accent
	fx["hot"] = max(float(fx["hot"]), seconds)
	fx["color"] = tint.lerp(Color(1.0, 0.3, 0.2), 0.35)
	var flash: ColorRect = fx["flash"]
	flash.color = Color(tint.r, tint.g, tint.b, 0.42)
	create_tween().tween_property(flash, "color:a", 0.0, 0.55).set_trans(Tween.TRANS_SINE)


func _event_all(seconds: float, color: Color = Color(0, 0, 0, 0)) -> void:
	for name in _fx:
		_event(name, seconds, color)


## Every frame: the lamps breathe or strobe, and a glint crosses each glass every few seconds.
func _dress_tick(delta: float) -> void:
	var k := 0
	for name in _fx:
		var fx: Dictionary = _fx[name]
		fx["hot"] = max(0.0, float(fx["hot"]) - delta)
		var hot: bool = float(fx["hot"]) > 0.0
		for n in range(2):
			var lamp: TextureRect = fx["lamps"][n]
			var level := 0.42 + 0.3 * sin(_time * 1.5 + k * 1.3 + n * PI)        # the pair breathe in turn
			var base: Color = Color(1.0, 0.3, 0.2)
			if hot:                                                              # and take turns flashing hard
				level = 0.95 if (int(_time * 13.0) + n) % 2 == 0 else 0.1
				base = fx["color"]
			elif _super_on:                                                      # a super: they glow in its colour, swelling slowly
				level = 0.75 + 0.2 * sin(_time * 2.2 + k * 0.9 + n * PI)
				base = _super_tint
			lamp.modulate = Color(base.r, base.g, base.b, level)
			lamp.scale = Vector2.ONE * (1.25 if hot and level > 0.5 else (1.1 if _super_on else 0.85))
		if _time >= float(fx["next"]):
			fx["next"] = _time + randf_range(6.0, 12.0)
			var glint: ColorRect = fx["glint"]
			glint.position.x = -140.0
			create_tween().tween_property(glint, "position:x", float(fx["wide"]) + 80.0, 1.1).set_trans(Tween.TRANS_SINE)
		if fx["tab"]:
			fx["tab"].color = fx["tab"].color.lerp(_accent, min(1.0, delta * 4.0))
		k += 1


## The supers, in the left panel: what has been hit of what it takes, as a bar filling; a running one in gold,
## its bar running down with its clock. Under them, what both spinners going at once is worth.
func _strip(state: String, together: String) -> void:
	var entries := state.split(";", false)
	for n in range(_super_rows.size()):
		var row: Dictionary = _super_rows[n]
		var f := entries[n].split("|") if n < entries.size() else PackedStringArray()
		row["row"].visible = f.size() >= 5
		if f.size() < 5:
			continue
		var left := int(f[4])
		var running := left > 0
		if running:
			row["most"] = max(int(row["most"]), left)
			row["name"].text = "%s  10X" % f[0]
			row["worth"].text = "0:%02d" % left
			row["fill"].size.x = WIDE * left / float(row["most"])
		else:
			row["most"] = 1
			row["name"].text = f[1]
			row["worth"].text = "%d / %d" % [int(f[2]), int(f[3])]
			row["fill"].size.x = WIDE * clampf(int(f[2]) / float(max(1, int(f[3]))), 0.0, 1.0)
		var own := Color.html(f[5]) if f.size() > 5 and f[5].length() == 6 else GLASS_UP
		var color := own.lerp(Color.WHITE, 0.3 + 0.25 * sin(_time * 3.0)) if running else CREAM      # a running one glows
		row["name"].add_theme_color_override("font_color", color)
		row["worth"].add_theme_color_override("font_color", color if running else DIM_TEXT)
		row["fill"].color = own if running else TEAL
		if f.size() > 7 and f[7] == "1":                 # its things cannot be made just now (combos in a multiball): greyed
			var grey := Color(0.42, 0.45, 0.56)
			row["name"].add_theme_color_override("font_color", grey)
			row["worth"].add_theme_color_override("font_color", grey)
			row["fill"].color = grey
			if not running:
				row["worth"].text = "NOT IN MULTIBALL"
		if not running and row["worth"].text != str(row.get("shown", "")) and int(f[2]) > 0:
			_event("George", 0.25, TEAL)                 # one more counted: the panel's lamps blink
		row["shown"] = row["worth"].text
		if running and not row["on"]:                    # it has just started: the row jumps
			row["row"].pivot_offset = row["row"].size / 2.0
			_pop(row["row"], 1.12, 0.6)
		row["on"] = running
	if together != _together.text:
		_together.text = together
		if together != "":
			_together.pivot_offset = _together.size / 2.0
			_pop(_together, 1.25, 0.4)


## Combos (core/pincore/combos.py). A meter across the foot of the television's picture, up while the next
## shot would be a combo: what that shot will pay, how long the run is so far, and a bar running down with
## its clock. A combo made jumps the meter and its points float up off it.
func _combo_build() -> void:
	var glass: Control = $View/TV/Clip
	_combo = Panel.new()
	var look := StyleBoxFlat.new()
	look.bg_color = Color(0.03, 0.05, 0.18, 0.9)
	look.set_corner_radius_all(20)
	look.set_border_width_all(4)
	look.border_color = Color(1.0, 0.89, 0.36)
	_combo.add_theme_stylebox_override("panel", look)
	_combo.size = Vector2(540.0, 92.0)
	_combo.position = glass.position + Vector2((glass.size.x - 540.0) / 2.0, glass.size.y - 108.0)
	_combo.pivot_offset = _combo.size / 2.0
	_combo.visible = false
	_combo.set_meta("look", look)
	$View/TV.add_child(_combo)
	$View/TV.move_child(_combo, $View/TV/Card.get_index())       # over the picture, under every card
	var font: Font = $View/TV/Card/Top.get_theme_font("font")
	_combo_big = Label.new()
	_combo_big.add_theme_font_override("font", font)
	_combo_big.add_theme_font_size_override("font_size", 46)
	_combo_big.add_theme_color_override("font_color", Color(1.0, 0.89, 0.36))
	_combo_big.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_combo_big.position = Vector2(0.0, 2.0)
	_combo_big.size = Vector2(540.0, 52.0)
	_combo_big.pivot_offset = _combo_big.size / 2.0
	_combo.add_child(_combo_big)
	_combo_small = Label.new()
	_combo_small.add_theme_font_override("font", font)
	_combo_small.add_theme_font_size_override("font_size", 22)
	_combo_small.add_theme_color_override("font_color", CREAM)
	_combo_small.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_combo_small.position = Vector2(0.0, 50.0)
	_combo_small.size = Vector2(540.0, 26.0)
	_combo.add_child(_combo_small)
	var back := ColorRect.new()
	back.color = Color(0.12, 0.18, 0.4)
	back.position = Vector2(24.0, 78.0)
	back.size = Vector2(492.0, 6.0)
	_combo.add_child(back)
	_combo_bar = ColorRect.new()
	_combo_bar.color = Color(1.0, 0.89, 0.36)
	_combo_bar.position = back.position
	_combo_bar.size = back.size
	_combo.add_child(_combo_bar)


func _combo_read(p: Dictionary) -> void:
	var times := int(p.get("combo_x", 0))
	var run := int(p.get("combo", 0))
	var serial := int(p.get("combo_serial", 0))
	var waiting := times > 1
	if waiting and serial != _combo_serial:          # the clock started again: a shot of the run was made
		_combo_seconds = maxf(1.0, float(p.get("combo_seconds", 5.0)))
		_combo_left = _combo_seconds
		_combo_big.text = "%dX NEXT SHOT" % times
		_combo_small.text = "SHOOT ANY FLASHING ARROW" if run < 2 else "%d WAY COMBO  -  KEEP GOING" % run
		if _combo_out and _combo_out.is_valid():
			_combo_out.kill()
		_combo_out = null
		_combo.visible = true
		_combo.modulate.a = 1.0
		_pop(_combo, 1.0 + 0.08 * mini(run, 5), 0.5)
		_pop(_combo_big, 1.3, 0.4)
	elif not waiting and _combo.visible and _combo_out == null:        # the run is over: the meter drops away
		_combo_out = create_tween()
		_combo_out.tween_property(_combo, "modulate:a", 0.0, 0.3)
		_combo_out.tween_callback(_combo.hide)
	_combo_serial = serial if waiting else -1
	if int(p.get("combo_held", 0)) == 1:             # the game's clock is waiting (the pop bumpers): so does the bar
		_combo_left = maxf(_combo_left, 0.35)
	var made := "%d:%d" % [_up, int(p.get("combo_count", 0))]
	if _combos != "" and made != _combos and made.get_slice(":", 0) == _combos.get_slice(":", 0):
		var last := str(p.get("combo_last", "")).split("|")
		_ring(_combo, Color(1.0, 0.89, 0.36))
		_event_all(0.5, Color(1.0, 0.89, 0.36))
		if last.size() == 3 and not $View/TV/Card.visible:       # a card has the picture: its words are not written over
			_float("%s  %sX" % [last[0], last[1]], _combo, Color(1.0, 0.89, 0.36), 44)
	_combos = made


func _combo_tick(delta: float) -> void:
	if _combo == null or not _combo.visible:
		return
	_combo_left = maxf(0.0, _combo_left - delta)
	var part := clampf(_combo_left / _combo_seconds, 0.0, 1.0)
	_combo_bar.size.x = 492.0 * part
	var late := part < 0.3                           # nearly out: the bar and the border go red and flutter
	var gold := Color(1.0, 0.89, 0.36)
	var color := Color(1.0, 0.3, 0.25) if late and int(_time * 10.0) % 2 == 0 else gold
	_combo_bar.color = color
	var look: StyleBoxFlat = _combo.get_meta("look")
	look.border_color = color.lerp(Color.WHITE, 0.3 + 0.3 * sin(_time * 12.0))


## The mystery award: the television spins through what it might be, then lands on what it is. And the video
## mode, which takes the television while the game says it is on.
func _mystery(p: Dictionary) -> void:
	var count := "%d:%d" % [_up, int(p.get("mystery_count", 0))]
	if _mysteries != "" and count != _mysteries and count.get_slice(":", 0) == _mysteries.get_slice(":", 0):
		_reel = str(p.get("mystery_reel", "")).split(";", false)
		_reel_end = str(p.get("mystery_last", "")).split("|")
		_reel_at = 0.0
		_event_all(2.2, Color(0.69, 0.55, 1.0))
	_mysteries = count
	if _video == null:
		_video = preload("res://slides/video.gd").new()
		_video.position = $View/TV/Clip.position
		_video.size = $View/TV/Clip.size
		$View/TV.add_child(_video)
		$View/TV.move_child(_video, $View/TV/Card.get_index())        # over the picture, under every card
	var on := int(p.get("video_on", 0)) == 1
	if on and not _video.running:
		_video.begin()
	elif not on and _video.running:
		_video.end()


## The spin itself: a slot machine's reel over the television. Seven awards are on show at once, rolling
## down past a gold window in the middle, fast and then slower, until the one drawn stops in the window.
## Then its line appears under it.
const SLOT_ROW := 78.0
const SLOT_SPIN := 1.7          # seconds the reel turns (the game gives the award at 2.2, and its card comes up)
const SLOT_SHOW := 0.6          # how long the reel stays once it has stopped: until that card

func _slot_build() -> void:
	var glass: Control = $View/TV/Clip
	_slot = Control.new()
	_slot.position = glass.position
	_slot.size = glass.size
	_slot.clip_contents = true
	_slot.visible = false
	$View/TV.add_child(_slot)
	$View/TV.move_child(_slot, $View/TV/Card.get_index())
	var dim := ColorRect.new()
	dim.color = Color(0.03, 0.05, 0.18, 0.86)
	dim.size = _slot.size
	_slot.add_child(dim)
	var font: Font = $View/TV/Card/Top.get_theme_font("font")
	var head := Label.new()
	head.text = "MYSTERY"
	head.add_theme_font_override("font", font)
	head.add_theme_font_size_override("font_size", 46)
	head.add_theme_color_override("font_color", Color(0.69, 0.55, 1.0))
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.position = Vector2(0.0, 14.0)
	head.size = Vector2(_slot.size.x, 60.0)
	_slot.add_child(head)
	var window := Control.new()                       # the reel shows through this
	window.position = Vector2(60.0, 84.0)
	window.size = Vector2(_slot.size.x - 120.0, SLOT_ROW * 5.0)
	window.clip_contents = true
	_slot.add_child(window)
	var back := ColorRect.new()
	back.color = Color(0.02, 0.03, 0.12, 0.9)
	back.size = window.size
	window.add_child(back)
	var pay := ColorRect.new()                        # the pay line: the middle row
	pay.color = Color(1.0, 0.86, 0.3, 0.16)
	pay.position = Vector2(0.0, SLOT_ROW * 2.0)
	pay.size = Vector2(window.size.x, SLOT_ROW)
	window.add_child(pay)
	for n in range(7):
		var row := Label.new()
		row.add_theme_font_override("font", font)
		row.add_theme_font_size_override("font_size", 40)
		row.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		row.clip_text = true
		row.size = Vector2(window.size.x, SLOT_ROW)
		row.pivot_offset = row.size / 2.0
		window.add_child(row)
		_slot_rows.append(row)
	for y in [SLOT_ROW * 2.0 - 3.0, SLOT_ROW * 3.0]:  # two gold bars frame the pay line
		var bar := ColorRect.new()
		bar.color = Color(1.0, 0.86, 0.3)
		bar.position = Vector2(0.0, y)
		bar.size = Vector2(window.size.x, 3.0)
		window.add_child(bar)
	_slot_line = Label.new()
	_slot_line.add_theme_font_override("font", font)
	_slot_line.add_theme_font_size_override("font_size", 28)
	_slot_line.add_theme_color_override("font_color", CREAM)
	_slot_line.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_slot_line.autowrap_mode = TextServer.AUTOWRAP_WORD
	_slot_line.position = Vector2(40.0, 84.0 + SLOT_ROW * 5.0 + 14.0)
	_slot_line.size = Vector2(_slot.size.x - 80.0, 110.0)
	_slot.add_child(_slot_line)


func _reel_tick(delta: float) -> void:
	if _reel_at < 0.0:
		return
	if _slot == null:
		_slot_build()
	if _reel_at == 0.0:                               # a new spin: the strip of names, ending on the award
		_strip_names.clear()
		for n in range(26):
			_strip_names.append(_reel[n % _reel.size()] if _reel.size() > 0 else "")
		_strip_names.append(_reel_end[0] if _reel_end.size() > 0 else "")
		for n in range(3):                            # and what would have come next, under it
			_strip_names.append(_reel[(n + 5) % _reel.size()] if _reel.size() > 0 else "")
		_slot.visible = true
		_slot.modulate.a = 1.0
		_slot_line.text = ""
		_landed = false
	_reel_at += delta
	var stop := float(_strip_names.size() - 4)        # the award's place on the strip
	var turn := clampf(_reel_at / SLOT_SPIN, 0.0, 1.0)
	var at := stop * (1.0 - pow(1.0 - turn, 3.0))     # fast, then slower, then still
	var first := int(floor(at))
	for n in range(_slot_rows.size()):
		var row: Label = _slot_rows[n]
		var index := first + n - 3
		row.text = _strip_names[index] if index >= 0 and index < _strip_names.size() else ""
		var off := float(n - 3) - (at - float(first))  # rows from the pay line: 0 is on it
		row.position.y = SLOT_ROW * (2.0 + off)
		var near := clampf(1.0 - absf(off), 0.0, 1.0)
		row.scale = Vector2.ONE * lerpf(0.72, 1.0, near)
		row.add_theme_color_override("font_color", DIM_TEXT.lerp(GLASS_UP, near))
	if turn >= 1.0 and not _landed:
		_landed = true
		_slot_line.text = _reel_end[1] if _reel_end.size() > 1 else ""
		_pop(_slot_rows[3], 1.25, 0.6)
		_shake($View/TV)
	if _reel_at >= SLOT_SPIN + SLOT_SHOW:
		_reel_at = -1.0
		var out := create_tween()
		out.tween_property(_slot, "modulate:a", 0.0, 0.25)
		out.tween_callback(_slot.hide)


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
