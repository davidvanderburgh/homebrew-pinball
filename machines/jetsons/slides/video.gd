extends Control
## The video modes: four small games on the television, each with one of the family.
##
##   rush    RUSH HOUR         Flying to work against the traffic, fast. Flippers: up and down a lane.
##   shop    SHOPPING SPREE    Jane buys what goes by on the belt. Each flipper throws a dollar from its till.
##   shoot   TARGET PRACTICE   Elroy shoots the drones that pop up, left flipper left and right flipper right,
##                             and must not shoot his friends. A drone's value is shown on it, and falls fast.
##   run     STOP THIS CRAZY THING!   George on the treadmill: left ducks, right jumps. Then his space car.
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
const HOW := {"rush": "FLIPPERS: UP AND DOWN", "shop": "EACH FLIPPER THROWS A DOLLAR.  BUY EVERYTHING BUT THE BILLS!",
			  "shoot": "LEFT FLIPPER LEFT, RIGHT FLIPPER RIGHT.  NOT YOUR FRIENDS!", "run": "LEFT FLIPPER DUCKS.  RIGHT FLIPPER JUMPS, TWICE FOR A DOUBLE.  GRAB THE SPROCKETS!"}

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
var _spared := OS.get_environment("PINBALL_VIDEO_SPARED") != ""      # a scripted run that must see all of a game: knocks do not end it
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
	var drift: float = 60.0 if _game in ["shop", "shoot"] else 260.0
	if _game == "rush":
		drift = 420.0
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
		var won := bool(call("_%s_won" % _game))
		_finish(won, "HOME IN TIME!" if won and _game == "run" else "")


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
	_state["streak"] = 0


func _rush_tick(delta: float, pace: float, _l: bool, _r: bool) -> void:
	var lane := clampi(int(MPF.game.player.get("video_lane", 1)), 0, 2)
	var want: float = LANES[lane] - 55.0
	_me.rotation = clampf((want - _me.position.y) * 0.004, -0.25, 0.25)
	_me.position.y = lerpf(_me.position.y, want, minf(1.0, delta * 14.0))
	_next -= delta
	if _next <= 0.0 and _time < LONG - 1.2:
		var speed := lerpf(600.0, 1250.0, pace)
		var first := randi() % 3
		_rush_spawn("car", first, speed)
		if pace > 0.3 and randf() < 0.45:                 # two abreast: only one lane is clear
			_rush_spawn("car", (first + 1 + randi() % 2) % 3, speed)
		elif pace > 0.15 and randf() < 0.3:               # Cogswell: he swerves at you
			_rush_spawn("rival", (first + 1) % 3, speed * 0.9)
		_next = lerpf(0.72, 0.36, pace) * randf_range(0.85, 1.15)
	_next2 -= delta
	if _next2 <= 0.0 and _time < LONG - 1.0:
		_rush_spawn("star", randi() % 3, lerpf(480.0, 860.0, pace))
		_next2 = randf_range(0.5, 1.0)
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
			create_tween().tween_property(node, "position:y", LANES[lane] - node.size.y / 2.0, 0.22).set_trans(Tween.TRANS_SINE)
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
		if int(thing["lane"]) == lane and thing["node"].position.x > size.x - 260.0:
			return
	var at := Vector2(size.x + 140.0, LANES[lane])
	var node: Control
	if kind == "star":
		node = _picture("res://art/burst.png", 64.0, at)
		node.modulate = GOLD
	else:
		var art: String = ["car_family", "car_sport", "car_bus", "car_scooter"][randi() % 4]
		node = _picture("res://art/%s.png" % art, 96.0, at, true)
		if kind == "rival":                               # the one that swerves at you: it is red-hot
			node.modulate = Color(1.0, 0.55, 0.5)
	_layer.move_child(node, 2)                            # under George's car
	_things.append({"node": node, "lane": lane, "kind": kind, "speed": speed, "swerved": false})


func _rush_won() -> bool:
	return true


# ---- SHOPPING SPREE: Jane ---------------------------------------------------------------------------------
## One conveyor belt of things with their prices on them, going left to right. Each flipper throws a dollar
## straight up from its till at the ring above it: a dollar that meets a thing buys it, and it flies up to
## the shopping list. A red BILL is not for buying: that till is shut for a moment. Fill the list to win.
const BELT := 300.0               # the belt's top: things stand on it
const LIST := 8
const GOODS := [["vm_hat", 300000], ["vm_shoe", 400000], ["vm_bag", 400000], ["vm_gift", 500000]]
const DOLLAR := Color(0.36, 0.78, 0.45)

func _tag(words: String, color: Color, points: int = 26) -> Label:
	var tag := Label.new()
	tag.text = words
	tag.add_theme_font_override("font", _font)
	tag.add_theme_font_size_override("font_size", points)
	tag.add_theme_color_override("font_color", color)
	tag.add_theme_color_override("font_outline_color", NAVY)
	tag.add_theme_constant_override("outline_size", 8)
	tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tag.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return tag


func _dollar(at: Vector2) -> Panel:
	var note := Panel.new()
	var look := StyleBoxFlat.new()
	look.bg_color = DOLLAR
	look.set_corner_radius_all(6)
	look.set_border_width_all(3)
	look.border_color = CREAM
	note.add_theme_stylebox_override("panel", look)
	note.size = Vector2(84.0, 44.0)
	note.pivot_offset = note.size / 2.0
	note.position = at - note.size / 2.0
	var sign := _tag("$", CREAM, 30)
	sign.size = note.size
	note.add_child(sign)
	_layer.add_child(note)
	return note


func _shop_begin() -> void:
	_block(Color(0.03, 0.06, 0.2, 0.75), Rect2(0.0, BELT, size.x, 30.0))            # the belt
	_block(CREAM, Rect2(0.0, BELT - 4.0, size.x, 6.0))
	_state["marks"] = []
	for n in range(10):
		_state["marks"].append(_block(Color(1, 1, 1, 0.3), Rect2(n * 100.0, BELT + 11.0, 36.0, 8.0)))
	_state["rings"] = []
	_state["tills"] = []
	for x in _sides:
		for y in range(int(BELT) + 44, int(size.y) - 150, 22):                      # a dotted line: where the dollar goes
			_block(Color(1, 1, 1, 0.22), Rect2(float(x) - 2.0, float(y), 4.0, 10.0))
		var ring := Panel.new()                                                     # where a thing must be to be bought
		var look := StyleBoxFlat.new()
		look.bg_color = Color(1.0, 0.86, 0.3, 0.1)
		look.set_corner_radius_all(70)
		look.set_border_width_all(5)
		look.border_color = GOLD
		ring.add_theme_stylebox_override("panel", look)
		ring.size = Vector2(140.0, 140.0)
		ring.pivot_offset = ring.size / 2.0
		ring.position = Vector2(float(x) - 70.0, BELT - 132.0)
		_layer.add_child(ring)
		_state["rings"].append(ring)
		_state["tills"].append(_dollar(Vector2(float(x), size.y - 96.0)))           # the till: a dollar waiting
	_me = _face("jane", 110.0, Vector2(size.x / 2.0, size.y - 100.0))
	_state["slots"] = []                                                            # the shopping list, along the top
	var first := size.x / 2.0 - LIST * 31.0
	for n in range(LIST):
		var slot := Panel.new()
		var look := StyleBoxFlat.new()
		look.bg_color = Color(0.03, 0.06, 0.2, 0.7)
		look.set_corner_radius_all(10)
		look.set_border_width_all(3)
		look.border_color = Color(1.0, 0.97, 0.84, 0.6)
		slot.add_theme_stylebox_override("panel", look)
		slot.size = Vector2(54.0, 54.0)
		slot.position = Vector2(first + n * 62.0, BELT - 215.0)
		_layer.add_child(slot)
		_state["slots"].append(slot)
	_state["flying"] = [null, null]           # each till's dollar in the air
	_state["shut"] = [0.0, 0.0]               # seconds each till stays shut after a bill
	_state["got"] = 0


func _shop_tick(delta: float, pace: float, pressed_left: bool, pressed_right: bool) -> void:
	var speed := lerpf(250.0, 520.0, pace)
	for mark in _state["marks"]:
		mark.position.x += speed * delta
		if mark.position.x > size.x:
			mark.position.x -= 1000.0
	for side in range(2):
		_state["shut"][side] = maxf(0.0, float(_state["shut"][side]) - delta)
		var shut := float(_state["shut"][side]) > 0.0
		var till: Control = _state["tills"][side]
		till.modulate = Color(1.0, 0.4, 0.4, 0.6) if shut else (Color(1, 1, 1, 0.35) if _state["flying"][side] != null else Color(1, 1, 1))
		var ring: Control = _state["rings"][side]
		ring.scale = Vector2.ONE * (1.0 + 0.04 * sin(_time * 6.0))
		var pressed := pressed_left if side == 0 else pressed_right
		if pressed and not shut and _state["flying"][side] == null:
			_state["flying"][side] = _dollar(Vector2(_sides[side], size.y - 96.0))
		var note: Control = _state["flying"][side]
		if note == null:
			continue
		note.position.y -= 1300.0 * delta
		if note.position.y > BELT - 110.0:
			continue
		var bought := false                                 # it is at the ring: is anything in it?
		for n in range(_things.size() - 1, -1, -1):
			var thing: Dictionary = _things[n]
			var node: Control = thing["node"]
			if absf(node.position.x + node.size.x / 2.0 - float(_sides[side])) > 62.0:
				continue
			bought = true
			if int(thing["worth"]) > 0:
				_shop_buy(n)
			else:                                           # the bill: this till is shut for a while
				_state["shut"][side] = 1.8
				_strike("NOT THE BILL!")
				_gone(n)
			break
		if not bought:
			_float("MISSED", Vector2(_sides[side], BELT - 120.0), CREAM)
		note.queue_free()
		_state["flying"][side] = null
	_next -= delta
	if _next <= 0.0 and _time < LONG - 1.0:
		var bill := randf() < lerpf(0.2, 0.34, pace)
		var pick: Array = ["vm_bill", 0] if bill else GOODS[randi() % GOODS.size()]
		var node := _picture("res://art/%s.png" % pick[0], 96.0, Vector2(-80.0, BELT - 54.0))
		var tag := _tag("BILL" if bill else _commas(int(pick[1])), Color(1.0, 0.4, 0.35) if bill else GOLD)
		tag.size = Vector2(200.0, 30.0)
		tag.position = Vector2(node.size.x / 2.0 - 100.0, node.size.y + 36.0)
		node.add_child(tag)
		if bill:
			node.modulate = Color(1.0, 0.62, 0.6)
		_things.append({"node": node, "worth": int(pick[1])})
		_next = lerpf(0.95, 0.5, pace) * randf_range(0.85, 1.2)
	for n in range(_things.size() - 1, -1, -1):
		var node: Control = _things[n]["node"]
		node.position.x += speed * delta
		if node.position.x > size.x + 40.0:
			_gone(n)
	_count.text = _commas(_score)
	if int(_state["got"]) >= LIST:
		_finish(true, "ALL BOUGHT!")


## A thing was bought: it is paid for, and flies up to the next place on the shopping list.
func _shop_buy(n: int) -> void:
	var thing: Dictionary = _things[n]
	var node: Control = thing["node"]
	_things.remove_at(n)
	_pay(int(thing["worth"]), node.position + Vector2(node.size.x / 2.0, -10.0))
	for child in node.get_children():
		child.queue_free()                                  # its price tag stays behind
	var slot: Control = _state["slots"][mini(LIST - 1, int(_state["got"]))]
	_state["got"] = int(_state["got"]) + 1
	var fly := create_tween().set_parallel(true)
	fly.tween_property(node, "position", slot.position + slot.size / 2.0 - node.size / 2.0, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	fly.tween_property(node, "scale", Vector2.ONE * (44.0 / node.size.y), 0.3)


func _shop_won() -> bool:
	return int(_state["got"]) >= LIST


# ---- TARGET PRACTICE: Elroy ----------------------------------------------------------------------------------
const FRIENDS := ["astro", "orbitty", "judy", "rosie"]
const DRONE_MOST := 1000000      # what a drone is worth the moment it appears
const DRONE_LEAST := 50000       # and just before it gets away

## What a drone is worth now: most of it goes in the first half of its time on show.
func _drone_worth(shown: Dictionary) -> int:
	var part := clampf(float(shown["left"]) / float(shown["long"]), 0.0, 1.0)
	return int(round(lerpf(DRONE_LEAST, DRONE_MOST, part * part) / 10000.0)) * 10000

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
					_pay(_drone_worth(shown), Vector2(_sides[side], 220.0))
				shown["node"].queue_free()
				_state["up"][side] = null
				shown = null
		if shown != null:
			shown["left"] = float(shown["left"]) - delta
			if shown["tag"] != null:
				shown["tag"].text = _commas(_drone_worth(shown))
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
			var tag: Label = null
			if not friend:                                  # its value, on it, running down
				tag = Label.new()
				tag.add_theme_font_override("font", _font)
				tag.add_theme_font_size_override("font_size", 34)
				tag.add_theme_color_override("font_color", GOLD)
				tag.add_theme_color_override("font_outline_color", NAVY)
				tag.add_theme_constant_override("outline_size", 10)
				tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
				tag.size = Vector2(260.0, 44.0)
				tag.position = Vector2(node.size.x / 2.0 - 130.0, node.size.y - 6.0)
				tag.text = _commas(DRONE_MOST)
				node.add_child(tag)
			_state["up"][side] = {"node": node, "friend": friend, "who": who, "left": long, "long": long, "tag": tag}
		_next = lerpf(0.75, 0.34, pace) * randf_range(0.8, 1.25)
	_count.text = "%s   %s" % [_commas(_score), "X".repeat(_strikes)]
	if _strikes >= 3:
		_finish(false, "THREE STRIKES!")


func _shoot_won() -> bool:
	return true


# ---- STOP THIS CRAZY THING!: George on the treadmill ------------------------------------------------------------
## The treadmill only gets faster. LEFT flipper ducks, RIGHT flipper jumps, and again in the air for a second,
## higher jump. Along the belt come:
##   a robot vacuum               jump it
##   a stack of two crates        only a double jump clears it
##   a drone at head height       duck under it
##   sprockets                    George's stock in trade: each is worth a star
## Last long enough and his space car pulls up. Then it is three lanes of sky: left flipper up, right flipper
## down, sprockets worth double and drones to miss, all the way home. Three knocks at any time ends it.
##
## George is the frames res://thumbs/sprites/george_<move>_<n>.png (tools/media/sprites.py, private media):
## run, jump (up, down), high, duck, trip, car. The things are pixel art to match (tools/media/pixel.py).
## A copy without his frames shows his face on a disc instead, and has no car.
const FLOOR := 510.0              # the top of the belt
const GRAVITY := 2700.0
const CAR_AT := 13.0              # seconds on the belt before the car comes

func _frames(name: String) -> Array:
	var found: Array = []
	while ResourceLoader.exists("res://thumbs/sprites/%s_%d.png" % [name, found.size()]):
		found.append(load("res://thumbs/sprites/%s_%d.png" % [name, found.size()]))
	return found


## A picture drawn in big pixels, at its own size and kept sharp.
func _px(file: String, at: Vector2) -> TextureRect:
	var node := _picture(file, 64.0, at)
	node.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	node.size = node.texture.get_size()
	node.pivot_offset = node.size / 2.0
	node.position = at - node.size / 2.0
	return node


func _show(picture: Texture2D) -> void:
	var me := _me as TextureRect
	if me == null or picture == null or me.texture == picture:
		return
	var feet := me.position + Vector2(me.size.x / 2.0, me.size.y)       # he stays standing where he was
	me.texture = picture
	me.size = picture.get_size()
	me.pivot_offset = me.size / 2.0
	me.position = feet - Vector2(me.size.x / 2.0, me.size.y)


func _run_begin() -> void:
	_state["belt"] = [_block(Color(0.75, 0.2, 0.25), Rect2(0.0, FLOOR + 4.0, size.x, 26.0)),
			_block(Color(1.0, 0.97, 0.84), Rect2(0.0, FLOOR, size.x, 6.0))]
	_state["marks"] = []
	for n in range(9):                                      # marks on the belt, so it is seen to move
		var mark := _block(Color(1, 1, 1, 0.35), Rect2(n * 110.0, FLOOR + 12.0, 40.0, 8.0))
		_state["marks"].append(mark)
		_state["belt"].append(mark)
	for move in ["run", "jump", "trip", "car"]:
		_state[move] = _frames("george_%s" % move)
	_state["duck_frames"] = _frames("george_duck")
	_state["high_frames"] = _frames("george_high")
	if _state["run"].is_empty():
		_me = _face("george", 130.0, Vector2(190.0, FLOOR - 65.0))
	else:
		_me = _px("res://art/burst.png", Vector2(190.0, FLOOR - 96.0))
		_show(_state["run"][0])
	_state["x"] = 190.0
	_state["high"] = 0.0              # how far off the belt
	_state["rise"] = 0.0              # and how fast he is going up
	_state["jumps"] = 0               # jumps since he last stood on it
	_state["duck"] = 0.0              # seconds of ducking left
	_state["hurt"] = 0.0
	_state["car_on"] = false
	_state["flying"] = 0.0            # seconds in the car


func _coin(at: Vector2) -> void:
	_things.append({"node": _px("res://art/px_sprocket.png", at), "kind": "coin"})


func _bar(file: String, at: Vector2) -> void:
	_things.append({"node": _px(file, at), "kind": "block"})


## The next thing along the belt, and the sprockets that go with it.
func _run_wave(part: float, x: float) -> void:
	var roll := randf()
	if roll < 0.3:                                          # a vacuum: sprockets in the arc of the jump over it
		_bar("res://art/px_vacuum.png", Vector2(x, FLOOR - 28.0))
		for n in range(3):
			_coin(Vector2(x + (n - 1) * 95.0, FLOOR - (250.0 if n == 1 else 190.0)))
	elif roll < 0.3 + lerpf(0.15, 0.25, part):              # two crates: a sprocket for the double jump
		_bar("res://art/px_crate.png", Vector2(x, FLOOR - 42.0))
		_bar("res://art/px_crate.png", Vector2(x, FLOOR - 126.0))
		_coin(Vector2(x, FLOOR - 330.0))
		_coin(Vector2(x + 90.0, FLOOR - 290.0))
	elif roll < 0.8:                                        # a drone at head height: sprockets along the floor under it
		_bar("res://art/px_drone.png", Vector2(x, FLOOR - 168.0))
		if part > 0.4 and randf() < 0.5:
			_bar("res://art/px_drone.png", Vector2(x + 130.0, FLOOR - 168.0))
		for n in range(3):
			_coin(Vector2(x + (n - 1) * 85.0, FLOOR - 50.0))
	else:                                                   # nothing in the way: a run of sprockets
		for n in range(5):
			_coin(Vector2(x + n * 80.0, FLOOR - 110.0))


func _run_tick(delta: float, pace: float, pressed_left: bool, pressed_right: bool) -> void:
	_state["hurt"] = maxf(0.0, float(_state["hurt"]) - delta)
	if _state["car_on"]:
		_car_tick(delta, pressed_left, pressed_right)
		return
	var part := clampf(_time / CAR_AT, 0.0, 1.0)
	var speed := lerpf(640.0, 1180.0, part)
	for mark in _state["marks"]:
		mark.position.x -= speed * delta
		if mark.position.x < -50.0:
			mark.position.x += 990.0
	if pressed_right and int(_state["jumps"]) < 2:          # right: a jump, and a second one in the air
		_state["rise"] = 900.0 if int(_state["jumps"]) == 0 else 820.0
		_state["jumps"] = int(_state["jumps"]) + 1
		_state["duck"] = 0.0
	if pressed_left and int(_state["jumps"]) == 0:          # left: down on all fours for a moment
		_state["duck"] = 0.55
	_state["duck"] = maxf(0.0, float(_state["duck"]) - delta)
	if int(_state["jumps"]) > 0:
		_state["high"] = float(_state["high"]) + float(_state["rise"]) * delta
		_state["rise"] = float(_state["rise"]) - GRAVITY * delta
		if float(_state["high"]) <= 0.0:
			_state["high"] = 0.0
			_state["jumps"] = 0
	var high := float(_state["high"])
	var ducking := float(_state["duck"]) > 0.0
	if not _state["run"].is_empty():
		var run: Array = _state["run"]
		var shown: Texture2D = run[int(_time * lerpf(11.0, 19.0, part)) % run.size()]
		if float(_state["hurt"]) > 0.0 and not _state["trip"].is_empty():
			shown = _state["trip"][0]
		if float(_state["hurt"]) <= 0.0:
			if int(_state["jumps"]) == 2 and not _state["high_frames"].is_empty():
				shown = _state["high_frames"][0]
			elif high > 0.0 and not _state["jump"].is_empty():
				shown = _state["jump"][0] if float(_state["rise"]) > 0.0 or _state["jump"].size() < 2 else _state["jump"][1]
			elif ducking and not _state["duck_frames"].is_empty():
				shown = _state["duck_frames"][0]
		_show(shown)
	_me.position = Vector2(float(_state["x"]) - _me.size.x / 2.0, FLOOR - _me.size.y - high)
	_next -= delta
	if _next <= 0.0 and _time < CAR_AT - 0.8:
		_run_wave(part, size.x + 120.0)
		_next = lerpf(0.82, 0.5, part) * randf_range(0.9, 1.2)
	var top := 90.0 if ducking and high <= 0.0 else 160.0   # how tall he is just now
	var me := Rect2(float(_state["x"]) - 26.0, FLOOR - high - top, 52.0, top - 10.0)
	for n in range(_things.size() - 1, -1, -1):
		var thing: Dictionary = _things[n]
		var node: Control = thing["node"]
		node.position.x -= speed * delta
		if node.position.x < -200.0:
			_gone(n)
			continue
		if thing["kind"] == "down" or not me.intersects(Rect2(node.position + node.size * 0.15, node.size * 0.7)):
			continue
		if thing["kind"] == "coin":
			_star(node.position)
			_gone(n)
			continue
		_strike("OOF!")
		_state["hurt"] = 0.4
		for other in _things:                               # whatever stood with it is knocked over too: one knock, not two
			if other["kind"] == "block" and absf(other["node"].position.x - node.position.x) < 160.0:
				other["kind"] = "down"
				other["node"].modulate.a = 0.35
	_count.text = "%s   %s" % [_commas(_score), "X".repeat(_strikes)]
	if _strikes >= 3 and not _spared:
		_finish(false, "HELP! JANE!")
	elif _time >= CAR_AT and high <= 0.0 and not _frames_of("car").is_empty():
		_car_begin()


func _frames_of(move: String) -> Array:
	var found = _state.get(move, [])
	return found if found is Array else []


## The space car pulls up and he is away: the belt drops out of the picture.
func _car_begin() -> void:
	_state["car_on"] = true
	for n in range(_things.size() - 1, -1, -1):
		_gone(n)
	for piece in _state["belt"]:
		create_tween().tween_property(piece, "position:y", size.y + 60.0, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_show(_frames_of("car")[0])
	_title.text = "HOP IN!\nLEFT FLIPPER UP, RIGHT FLIPPER DOWN"
	_next = 1.2
	MPF.server.send_event("video_bonus")


func _car_tick(delta: float, _l: bool, _r: bool) -> void:
	_state["flying"] = float(_state["flying"]) + delta
	if float(_state["flying"]) > 1.6:
		_title.text = ""
	var car: Array = _frames_of("car")
	if float(_state["hurt"]) <= 0.0:
		_show(car[int(_time * 10.0) % car.size()])
	var lane := clampi(int(MPF.game.player.get("video_lane", 1)), 0, 2)
	var want: float = LANES[lane] - _me.size.y / 2.0
	_me.position.x = float(_state["x"]) - _me.size.x / 2.0 + 40.0
	_me.position.y = lerpf(_me.position.y, want, minf(1.0, delta * 12.0))
	_me.modulate = Color(1.0, 0.6, 0.6) if float(_state["hurt"]) > 0.0 else Color(1, 1, 1)
	var speed := 1250.0
	_next -= delta
	if _next <= 0.0 and _time < LONG - 0.9:
		var clear := randi() % 3                            # one lane of sprockets, and a drone or two in the others
		for n in range(4):
			_coin(Vector2(size.x + 100.0 + n * 85.0, LANES[clear]))
		_bar("res://art/px_drone.png", Vector2(size.x + 190.0, LANES[(clear + 1 + randi() % 2) % 3]))
		if randf() < 0.45:
			_bar("res://art/px_drone.png", Vector2(size.x + 330.0, LANES[(clear + 1) % 3]))
		_next = randf_range(0.5, 0.7)
	var me := Rect2(_me.position + _me.size * Vector2(0.2, 0.3), _me.size * Vector2(0.6, 0.55))
	for n in range(_things.size() - 1, -1, -1):
		var thing: Dictionary = _things[n]
		var node: Control = thing["node"]
		node.position.x -= speed * delta
		if node.position.x < -200.0:
			_gone(n)
			continue
		if not me.intersects(Rect2(node.position + node.size * 0.15, node.size * 0.7)):
			continue
		if thing["kind"] == "coin":
			_pay(500000, node.position)                     # worth double from the car
		else:
			_strike("BUMP!")
			_state["hurt"] = 0.4
		_gone(n)
	_count.text = "%s   %s" % [_commas(_score), "X".repeat(_strikes)]
	if _strikes >= 3 and not _spared:
		_finish(false, "HELP! JANE!")


func _run_won() -> bool:
	return bool(_state["car_on"])
