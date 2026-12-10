extends Control
## The video modes: four small games on the television, each with one of the family.
##
##   rush    RUSH HOUR         George flies to work against the traffic. Flippers: up and down a lane.
##   shop    SHOPPING SPREE    Jane grabs what goes by on the shelves. Each flipper throws a grab from its side.
##   shoot   TARGET PRACTICE   Elroy shoots the drones that pop up, left flipper left and right flipper right,
##                             and must not shoot his friends.
##   run     WALKIES           Astro on the treadmill. Either flipper jumps.
##
## The game (core/pincore/mystery.py) starts and ends one through the player value video_on, and says
## which with video_game. It counts the flippers (video_left, video_right) and keeps a lane (video_lane).
## This tells the game what happened: video_star (a star or a bone), video_points (points=N), video_crash,
## and video_done (success 1 or 0). The game scores; this only draws and plays.
##
## The faces are frames of the show (res://thumbs/faces, private media). Without them a face is a plain disc.
## hud.gd makes one of these over the television's picture and calls begin() and end().

const LONG := 22.0
const CREAM := Color(1.0, 0.97, 0.84)
const GOLD := Color(1.0, 0.86, 0.3)
const NAVY := Color(0.03, 0.06, 0.2)
const HOW := {"rush": "FLIPPERS: UP AND DOWN", "shop": "EACH FLIPPER GRABS FROM ITS SIDE",
			  "shoot": "LEFT FLIPPER LEFT, RIGHT FLIPPER RIGHT.  NOT YOUR FRIENDS!", "run": "EITHER FLIPPER JUMPS"}

var running := false
var _game := ""
var _time := 0.0
var _over := -1.0         # seconds since it ended, or -1 while playing
var _left := 0            # the flipper counts when last looked
var _right := 0
var _things: Array = []   # whatever moves: dictionaries, each with a "node"
var _layer: Control       # the game's own pictures, cleared for each game
var _sky: Array = []
var _title: Label
var _count: Label
var _clock: ColorRect
var _score := 0           # what this game has told the game it is worth, for the corner
var _strikes := 0
var _next := 0.0
var _next2 := 0.0
var _me: Control          # the player's own piece
var _sides: Array = []    # across the screen: where the left flipper's things are, and the right's
var _state := {}          # each game's own odds and ends
var _font: Font = load("res://fonts/Righteous-Regular.ttf")


func _ready() -> void:
	clip_contents = true
	visible = false
	_sides = [size.x * 0.27, size.x * 0.73]
	for n in range(2):                                   # the sky, twice, sliding past
		var sky := TextureRect.new()
		sky.texture = load("res://art/sky.png")
		sky.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		sky.stretch_mode = TextureRect.STRETCH_SCALE
		sky.size = Vector2(1280.0, size.y)
		sky.position = Vector2(1280.0 * n, 0.0)
		add_child(sky)
		_sky.append(sky)
	var shade := ColorRect.new()
	shade.color = Color(0.03, 0.06, 0.2, 0.4)
	shade.size = size
	add_child(shade)
	_layer = Control.new()
	_layer.size = size
	add_child(_layer)
	_title = _words(40, GOLD, Vector2(0.0, 16.0), HORIZONTAL_ALIGNMENT_CENTER)
	_title.autowrap_mode = TextServer.AUTOWRAP_WORD
	_title.size = Vector2(size.x, 220.0)
	_count = _words(28, CREAM, Vector2(-22.0, 20.0), HORIZONTAL_ALIGNMENT_RIGHT)
	var back := ColorRect.new()
	back.color = Color(0.03, 0.06, 0.2, 0.7)
	back.position = Vector2(60.0, size.y - 30.0)
	back.size = Vector2(size.x - 120.0, 12.0)
	add_child(back)
	_clock = ColorRect.new()
	_clock.color = Color(0.45, 0.9, 0.92)
	_clock.position = back.position
	_clock.size = back.size
	add_child(_clock)


# ---- pieces every game uses ----------------------------------------------------------------------
func _words(points: int, color: Color, at: Vector2, align: int) -> Label:
	var label := Label.new()
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", points)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_outline_color", NAVY)
	label.add_theme_constant_override("outline_size", 10)
	label.horizontal_alignment = align
	label.position = at
	label.size = Vector2(size.x, 60.0)
	add_child(label)
	return label


func _picture(file: String, tall: float, at: Vector2, flip: bool = false) -> TextureRect:
	var node := TextureRect.new()
	node.texture = load(file) if ResourceLoader.exists(file) else load("res://art/burst.png")
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	node.size = Vector2(tall * node.texture.get_width() / float(node.texture.get_height()), tall)
	node.pivot_offset = node.size / 2.0
	node.position = at - node.size / 2.0
	node.flip_h = flip
	_layer.add_child(node)
	return node


## One of the family, as a round picture. A plain disc with their initial if this copy has no faces.
func _face(who: String, tall: float, at: Vector2) -> Control:
	var file := "res://thumbs/faces/%s.png" % who
	if ResourceLoader.exists(file):
		return _picture(file, tall, at)
	var disc := Panel.new()
	var look := StyleBoxFlat.new()
	look.bg_color = Color(0.45, 0.9, 0.92)
	look.set_corner_radius_all(int(tall / 2.0))
	look.set_border_width_all(6)
	look.border_color = CREAM
	disc.add_theme_stylebox_override("panel", look)
	disc.size = Vector2(tall, tall)
	disc.pivot_offset = disc.size / 2.0
	disc.position = at - disc.size / 2.0
	var letter := Label.new()
	letter.text = who.left(1).to_upper()
	letter.add_theme_font_override("font", _font)
	letter.add_theme_font_size_override("font_size", int(tall * 0.55))
	letter.add_theme_color_override("font_color", NAVY)
	letter.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	letter.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	letter.size = disc.size
	disc.add_child(letter)
	_layer.add_child(disc)
	return disc


func _block(color: Color, rect: Rect2) -> ColorRect:
	var node := ColorRect.new()
	node.color = color
	node.position = rect.position
	node.size = rect.size
	_layer.add_child(node)
	return node


## Points for something in the game: the game is told, and they float up from where it happened.
func _pay(points: int, at: Vector2) -> void:
	_score += points
	MPF.server.send_event_with_args("video_points", {"points": points})
	_float("+%s" % _commas(points), at, GOLD)


func _star(at: Vector2) -> void:
	_score += 250000
	MPF.server.send_event("video_star")
	_float("+250,000", at, GOLD)


func _float(words: String, at: Vector2, color: Color) -> void:
	var label := Label.new()
	label.text = words
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", 30)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_outline_color", NAVY)
	label.add_theme_constant_override("outline_size", 8)
	label.position = at - Vector2(130.0, 20.0)
	label.size = Vector2(260.0, 40.0)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(label)
	var up := create_tween().set_parallel(true)
	up.tween_property(label, "position:y", label.position.y - 70.0, 0.7)
	up.tween_property(label, "modulate:a", 0.0, 0.7)
	up.chain().tween_callback(label.queue_free)


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return digits + out


func _gone(n: int) -> void:
	_things[n]["node"].queue_free()
	_things.remove_at(n)


func _strike(why: String) -> void:
	_strikes += 1
	MPF.server.send_event("video_crash")
	_float(why, Vector2(size.x / 2.0, size.y / 2.0), Color(1.0, 0.4, 0.35))
	var flash := create_tween()
	flash.tween_property(_layer, "modulate", Color(1.0, 0.5, 0.5), 0.05)
	flash.tween_property(_layer, "modulate", Color(1, 1, 1), 0.3)


# ---- starting and stopping -------------------------------------------------------------------------
func begin() -> void:
	var p: Dictionary = MPF.game.player
	_game = str(p.get("video_game", "rush"))
	if not HOW.has(_game):
		_game = "rush"
	for child in _layer.get_children():
		child.queue_free()
	_things.clear()
	_state.clear()
	running = true
	visible = true
	modulate.a = 0.0
	_layer.modulate = Color(1, 1, 1)
	create_tween().tween_property(self, "modulate:a", 1.0, 0.25)
	_time = 0.0
	_over = -1.0
	_score = 0
	_strikes = 0
	_next = 1.8                                          # a moment to read the screen first
	_next2 = 1.0
	_left = int(p.get("video_left", 0))
	_right = int(p.get("video_right", 0))
	_title.text = "%s\n%s" % [str(p.get("video_name", "VIDEO MODE")), HOW[_game]]
	_count.text = ""
	call("_%s_begin" % _game)


func end() -> void:
	if not running:
		return
	running = false
	var out := create_tween()
	out.tween_property(self, "modulate:a", 0.0, 0.3)
	out.tween_callback(hide)


func _process(delta: float) -> void:
	if not running:
		return
	var drift := 60.0 if _game in ["shop", "shoot"] else 260.0
	for sky in _sky:
		sky.position.x -= drift * delta
		if sky.position.x <= -1280.0:
			sky.position.x += 2560.0
	if _over >= 0.0:
		_over += delta
		return
	_time += delta
	var p: Dictionary = MPF.game.player
	var left := int(p.get("video_left", 0))
	var right := int(p.get("video_right", 0))
	var pressed_left := left > _left
	var pressed_right := right > _right
	_left = left
	_right = right
	if _time > 2.4:
		_title.text = ""
	_clock.size.x = (size.x - 120.0) * clampf(1.0 - _time / LONG, 0.0, 1.0)
	_count.text = _commas(_score)
	call("_%s_tick" % _game, delta, clampf(_time / LONG, 0.0, 1.0), pressed_left, pressed_right)
	if _over < 0.0 and _time >= LONG:
		_finish(bool(call("_%s_won" % _game)))


func _finish(made_it: bool, words: String = "") -> void:
	if _over >= 0.0:
		return
	_over = 0.0
	_title.text = words if words != "" else ("YOU MADE IT!" if made_it else "TIME!")
	_title.text += "\n%s" % _commas(_score)
	var later := create_tween()
	later.tween_interval(1.6)
	later.tween_callback(func() -> void: MPF.server.send_event_with_args("video_done", {"success": 1 if made_it else 0}))


# ---- RUSH HOUR: George ---------------------------------------------------------------------------------
const LANES := [150.0, 320.0, 490.0]

func _rush_begin() -> void:
	for n in range(1, 3):
		_block(Color(1, 1, 1, 0.18), Rect2(0.0, (LANES[n - 1] + LANES[n]) / 2.0 - 2.0, size.x, 4.0))
	_me = Control.new()
	_me.size = Vector2(220.0, 110.0)
	_me.pivot_offset = _me.size / 2.0
	_me.position = Vector2(60.0, LANES[1] - 55.0)
	_layer.add_child(_me)
	var car := _picture("res://art/car_red.png", 104.0, Vector2.ZERO)
	car.get_parent().remove_child(car)
	car.position = Vector2(0.0, 6.0)
	_me.add_child(car)
	var george := _face("george", 62.0, Vector2.ZERO)     # George's head where the dome is
	george.get_parent().remove_child(george)
	george.position = Vector2(car.size.x / 2.0 - 31.0, -22.0)
	_me.add_child(george)
	_state["streak"] = 0


func _rush_tick(delta: float, pace: float, _l: bool, _r: bool) -> void:
	var lane := clampi(int(MPF.game.player.get("video_lane", 1)), 0, 2)
	var want: float = LANES[lane] - 55.0
	_me.rotation = clampf((want - _me.position.y) * 0.004, -0.25, 0.25)
	_me.position.y = lerpf(_me.position.y, want, minf(1.0, delta * 14.0))
	_next -= delta
	if _next <= 0.0 and _time < LONG - 1.2:
		var speed := lerpf(430.0, 900.0, pace)
		var first := randi() % 3
		_rush_spawn("car", first, speed)
		if pace > 0.3 and randf() < 0.45:                 # two abreast: only one lane is clear
			_rush_spawn("car", (first + 1 + randi() % 2) % 3, speed)
		elif pace > 0.15 and randf() < 0.3:               # Cogswell: he swerves at you
			_rush_spawn("rival", (first + 1) % 3, speed * 0.9)
		_next = lerpf(1.0, 0.5, pace) * randf_range(0.85, 1.15)
	_next2 -= delta
	if _next2 <= 0.0 and _time < LONG - 1.0:
		_rush_spawn("star", randi() % 3, lerpf(340.0, 620.0, pace))
		_next2 = randf_range(0.7, 1.3)
	var me := Rect2(_me.position + Vector2(24.0, 30.0), Vector2(170.0, 60.0))
	for n in range(_things.size() - 1, -1, -1):
		var thing: Dictionary = _things[n]
		var node: Control = thing["node"]
		node.position.x -= float(thing["speed"]) * delta
		if thing["kind"] == "star":
			node.rotation += delta * 3.0
		if thing["kind"] == "rival" and not thing["swerved"] and node.position.x < size.x * 0.62:
			thing["swerved"] = true                        # he comes across to the lane you are in
			thing["lane"] = lane
			create_tween().tween_property(node, "position:y", LANES[lane] - node.size.y / 2.0, 0.28).set_trans(Tween.TRANS_SINE)
		if node.position.x < -node.size.x - 20.0:
			if thing["kind"] == "star":
				_state["streak"] = 0                      # one got away: the run of stars is over
			_gone(n)
			continue
		if not me.intersects(Rect2(node.position + node.size * 0.15, node.size * 0.7)):
			continue
		if thing["kind"] == "star":
			_state["streak"] = mini(4, int(_state["streak"]) + 1)
			if int(_state["streak"]) > 1:
				_pay(250000 * int(_state["streak"]), node.position)
				_float("%dX" % int(_state["streak"]), node.position + Vector2(0.0, 36.0), CREAM)
			else:
				_star(node.position)
			_gone(n)
		else:
			MPF.server.send_event("video_crash")
			var spin := create_tween().set_parallel(true)
			spin.tween_property(_me, "rotation", 5.0, 0.9)
			spin.tween_property(_me, "position:y", size.y + 90.0, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			_finish(false, "CRASH!")
			return


func _rush_spawn(kind: String, lane: int, speed: float) -> void:
	for thing in _things:
		if int(thing["lane"]) == lane and thing["node"].position.x > size.x - 340.0:
			return
	var at := Vector2(size.x + 140.0, LANES[lane])
	var node: Control
	if kind == "star":
		node = _picture("res://art/burst.png", 64.0, at)
		node.modulate = GOLD
	else:
		var art: String = ["car_family", "car_sport", "car_bus", "car_scooter"][randi() % 4]
		node = _picture("res://art/%s.png" % art, 96.0, at, true)
		if kind == "rival":
			var boss := _face("cogswell", 60.0, Vector2.ZERO)
			boss.get_parent().remove_child(boss)
			boss.position = Vector2(node.size.x / 2.0 - 30.0, -34.0)
			node.add_child(boss)
	_layer.move_child(node, 2)                            # under George's car
	_things.append({"node": node, "lane": lane, "kind": kind, "speed": speed, "swerved": false})


func _rush_won() -> bool:
	return true


# ---- SHOPPING SPREE: Jane ---------------------------------------------------------------------------------
const SHELVES := [150.0, 270.0]
const GOODS := [["vm_hat", 300000], ["vm_shoe", 400000], ["vm_gift", 500000]]

func _shop_begin() -> void:
	for y in SHELVES:
		_block(Color(1.0, 0.97, 0.84, 0.85), Rect2(0.0, float(y) + 46.0, size.x, 8.0))
	for x in _sides:
		_block(Color(1, 1, 1, 0.1), Rect2(float(x) - 3.0, 90.0, 6.0, size.y - 220.0))
	_me = _face("jane", 130.0, Vector2(size.x / 2.0, size.y - 105.0))
	_state["grabs"] = [null, null]
	_state["stuck"] = 0.0
	_state["got"] = 0


func _shop_tick(delta: float, pace: float, pressed_left: bool, pressed_right: bool) -> void:
	_state["stuck"] = maxf(0.0, float(_state["stuck"]) - delta)
	_me.modulate = Color(1.0, 0.6, 0.6) if float(_state["stuck"]) > 0.0 else Color(1, 1, 1)
	for side in range(2):
		var pressed := pressed_left if side == 0 else pressed_right
		if pressed and _state["grabs"][side] == null and float(_state["stuck"]) <= 0.0:
			_state["grabs"][side] = _picture("res://art/vm_bag.png", 70.0, Vector2(_sides[side], size.y - 150.0))
		var grab: Control = _state["grabs"][side]
		if grab == null:
			continue
		grab.position.y -= 1000.0 * delta
		var hit := Rect2(grab.position, grab.size)
		for n in range(_things.size() - 1, -1, -1):
			var thing: Dictionary = _things[n]
			var node: Control = thing["node"]
			if not hit.intersects(Rect2(node.position + node.size * 0.1, node.size * 0.8)):
				continue
			if int(thing["worth"]) > 0:
				_state["got"] = int(_state["got"]) + 1
				_pay(int(thing["worth"]), node.position)
			else:                                           # the bill: the card is declined for a while
				_state["stuck"] = 1.6
				_strike("DECLINED!")
			_gone(n)
			grab.queue_free()
			_state["grabs"][side] = null
			break
		if _state["grabs"][side] != null and grab.position.y < 60.0:
			grab.queue_free()
			_state["grabs"][side] = null
	_next -= delta
	if _next <= 0.0 and _time < LONG - 1.0:
		var shelf := randi() % 2
		var way := 1.0 if shelf == 0 else -1.0             # the top shelf runs right, the lower one left
		var pick: Array = ["vm_bill", 0] if randf() < 0.22 else GOODS[randi() % GOODS.size()]
		var node := _picture("res://art/%s.png" % pick[0], 84.0, Vector2(-70.0 if way > 0.0 else size.x + 70.0, SHELVES[shelf]))
		_things.append({"node": node, "worth": int(pick[1]), "speed": way * lerpf(230.0, 470.0, pace) * randf_range(0.85, 1.2)})
		_next = lerpf(0.75, 0.38, pace)
	for n in range(_things.size() - 1, -1, -1):
		var node: Control = _things[n]["node"]
		node.position.x += float(_things[n]["speed"]) * delta
		if node.position.x < -200.0 or node.position.x > size.x + 200.0:
			_gone(n)
	_count.text = "%s   %d OF 8" % [_commas(_score), int(_state["got"])]


func _shop_won() -> bool:
	return int(_state["got"]) >= 8


# ---- TARGET PRACTICE: Elroy ----------------------------------------------------------------------------------
const FRIENDS := ["astro", "orbitty", "judy", "rosie"]

func _shoot_begin() -> void:
	for x in _sides:
		var hole := Panel.new()
		var look := StyleBoxFlat.new()
		look.bg_color = Color(0.02, 0.03, 0.12, 0.85)
		look.set_corner_radius_all(120)
		look.set_border_width_all(8)
		look.border_color = Color(0.45, 0.9, 0.92)
		hole.add_theme_stylebox_override("panel", look)
		hole.size = Vector2(240.0, 240.0)
		hole.position = Vector2(float(x) - 120.0, 150.0)
		_layer.add_child(hole)
	_me = _face("elroy", 120.0, Vector2(size.x / 2.0, size.y - 100.0))
	_state["up"] = [null, null]                           # what is showing in each porthole
	_state["hits"] = 0


func _shoot_tick(delta: float, pace: float, pressed_left: bool, pressed_right: bool) -> void:
	for side in range(2):
		var shown = _state["up"][side]
		var pressed := pressed_left if side == 0 else pressed_right
		if pressed:
			var beam := Line2D.new()                        # the shot: a line from Elroy to that porthole
			beam.add_point(_me.position + _me.size / 2.0)
			beam.add_point(Vector2(_sides[side], 270.0))
			beam.width = 7.0
			beam.default_color = Color(1.0, 0.4, 0.5)
			_layer.add_child(beam)
			var fade := create_tween()
			fade.tween_property(beam, "modulate:a", 0.0, 0.18)
			fade.tween_callback(beam.queue_free)
			if shown != null:
				if shown["friend"]:
					_strike("NOT %s!" % str(shown["who"]).to_upper())
				else:
					_state["hits"] = int(_state["hits"]) + 1
					_pay(200000 + int(300000.0 * clampf(float(shown["left"]) / float(shown["long"]), 0.0, 1.0)), Vector2(_sides[side], 220.0))
				shown["node"].queue_free()
				_state["up"][side] = null
				shown = null
		if shown != null:
			shown["left"] = float(shown["left"]) - delta
			if float(shown["left"]) <= 0.0:
				if not shown["friend"]:
					_strike("IT GOT AWAY!")
				shown["node"].queue_free()
				_state["up"][side] = null
	_next -= delta
	if _next <= 0.0 and _time < LONG - 0.8:
		var side := randi() % 2
		if _state["up"][side] == null:
			var friend := randf() < 0.28
			var who: String = FRIENDS[randi() % FRIENDS.size()]
			var at := Vector2(_sides[side], 270.0)
			var node: Control = _face(who, 170.0, at) if friend else _picture("res://art/vm_drone.png", 130.0, at)
			node.scale = Vector2.ONE * 0.2
			create_tween().tween_property(node, "scale", Vector2.ONE, 0.14).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			var long := lerpf(1.15, 0.6, pace)
			_state["up"][side] = {"node": node, "friend": friend, "who": who, "left": long, "long": long}
		_next = lerpf(0.75, 0.34, pace) * randf_range(0.8, 1.25)
	_count.text = "%s   %s" % [_commas(_score), "X".repeat(_strikes)]
	if _strikes >= 3:
		_finish(false, "THREE STRIKES!")


func _shoot_won() -> bool:
	return true


# ---- WALKIES: Astro ---------------------------------------------------------------------------------------------
const FLOOR := 470.0

func _run_begin() -> void:
	_block(Color(0.75, 0.2, 0.25), Rect2(0.0, FLOOR + 44.0, size.x, 26.0))          # the treadmill's belt
	_block(Color(1.0, 0.97, 0.84), Rect2(0.0, FLOOR + 40.0, size.x, 6.0))
	_state["marks"] = []
	for n in range(9):                                      # marks on the belt, so it is seen to move
		_state["marks"].append(_block(Color(1, 1, 1, 0.35), Rect2(n * 110.0, FLOOR + 52.0, 40.0, 8.0)))
	_me = _face("astro", 120.0, Vector2(190.0, FLOOR - 20.0))
	_state["up"] = 0.0                                      # how far through a jump: 0 on the ground
	_state["got"] = 0


func _run_tick(delta: float, pace: float, pressed_left: bool, pressed_right: bool) -> void:
	var speed := lerpf(420.0, 880.0, pace)
	for mark in _state["marks"]:
		mark.position.x -= speed * delta
		if mark.position.x < -50.0:
			mark.position.x += 990.0
	if (pressed_left or pressed_right) and float(_state["up"]) <= 0.0:
		_state["up"] = 0.0001
	if float(_state["up"]) > 0.0:
		_state["up"] = float(_state["up"]) + delta / 0.62
		if float(_state["up"]) >= 1.0:
			_state["up"] = 0.0
	var lift := sin(PI * float(_state["up"])) * 190.0
	_me.position.y = FLOOR - 80.0 - lift
	_me.rotation = sin(_time * 14.0) * 0.08 if lift < 1.0 else float(_state["up"]) * TAU
	_next -= delta
	if _next <= 0.0 and _time < LONG - 1.0:
		var hurdle := randf() < 0.55
		var node := _picture("res://art/%s.png" % ("vm_hurdle" if hurdle else "vm_vacuum"), 92.0 if hurdle else 70.0,
				Vector2(size.x + 80.0, FLOOR - 6.0 if hurdle else FLOOR + 6.0))
		_things.append({"node": node, "kind": "block"})
		if randf() < 0.6:                                   # a bone over it, for jumping at the right moment
			_things.append({"node": _picture("res://art/vm_bone.png", 44.0, Vector2(size.x + 80.0, FLOOR - 200.0)), "kind": "bone"})
		_next = lerpf(1.25, 0.62, pace) * randf_range(0.85, 1.25)
	var me := Rect2(_me.position + Vector2(24.0, 24.0), _me.size - Vector2(48.0, 40.0))
	for n in range(_things.size() - 1, -1, -1):
		var thing: Dictionary = _things[n]
		var node: Control = thing["node"]
		node.position.x -= speed * delta
		if node.position.x < -200.0:
			_gone(n)
			continue
		if not me.intersects(Rect2(node.position + node.size * 0.18, node.size * 0.64)):
			continue
		if thing["kind"] == "bone":
			_state["got"] = int(_state["got"]) + 1
			_star(node.position)
		else:
			_strike("OOF!")
		_gone(n)
	_count.text = "%s   %s" % [_commas(_score), "X".repeat(_strikes)]
	if _strikes >= 3:
		_finish(false, "DOG TIRED!")


func _run_won() -> bool:
	return true
