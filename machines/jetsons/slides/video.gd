extends Control
## The video mode: RUSH HOUR. Your car flies left to right through oncoming traffic in three lanes.
## The flippers move it up and down (the game keeps which lane: the player value video_lane). Stars are
## worth points; touching a car ends it; twenty seconds without a crash is getting through.
##
## The game (core/pincore/mystery.py) starts and ends it through the player value video_on. This tells
## the game what happened with the events video_star and video_done (success 1 or 0), and the game scores.
## hud.gd makes one of these over the television's picture and calls begin() and end().

const LANES := [150.0, 320.0, 490.0]      # the middle of each lane, down the screen
const LONG := 20.0                        # seconds to get through
const CAR_X := 150.0
const CAR_TALL := 104.0

var running := false
var _time := 0.0
var _over := 0.0          # seconds since it ended (crashed or got through), or -1 while playing
var _next_car := 0.0
var _next_star := 0.6
var _things: Array = []   # {node, lane, kind: "car" or "star", speed}
var _art: Array = []
var _mine: TextureRect
var _sky: Array = []
var _title: Label
var _clock: ColorRect
var _count: Label
var _stars := 0
var _font: Font = load("res://fonts/Righteous-Regular.ttf")
var _star_art: Texture2D = load("res://art/burst.png")


func _ready() -> void:
	clip_contents = true
	visible = false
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
	shade.color = Color(0.03, 0.06, 0.2, 0.35)
	shade.size = size
	add_child(shade)
	for n in range(1, 3):                                # the lane lines
		var line := ColorRect.new()
		line.color = Color(1, 1, 1, 0.18)
		line.position = Vector2(0.0, (LANES[n - 1] + LANES[n]) / 2.0 - 2.0)
		line.size = Vector2(size.x, 4.0)
		add_child(line)
	for file in ["car_family", "car_sport", "car_bus", "car_scooter"]:
		if ResourceLoader.exists("res://art/%s.png" % file):
			_art.append(load("res://art/%s.png" % file))
	_mine = TextureRect.new()
	_mine.texture = load("res://art/car_red.png") if ResourceLoader.exists("res://art/car_red.png") else load("res://art/car.png")
	_mine.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_mine.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_mine.size = Vector2(CAR_TALL * _mine.texture.get_width() / float(_mine.texture.get_height()), CAR_TALL)
	_mine.pivot_offset = _mine.size / 2.0
	add_child(_mine)
	_title = _words(44, Color(1.0, 0.86, 0.3), Vector2(0.0, 18.0), HORIZONTAL_ALIGNMENT_CENTER)
	_count = _words(30, Color(1.0, 0.97, 0.84), Vector2(-24.0, 22.0), HORIZONTAL_ALIGNMENT_RIGHT)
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


func _words(points: int, color: Color, at: Vector2, align: int) -> Label:
	var label := Label.new()
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", points)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_outline_color", Color(0.03, 0.06, 0.2))
	label.add_theme_constant_override("outline_size", 10)
	label.horizontal_alignment = align
	label.position = at
	label.size = Vector2(size.x, 60.0)
	add_child(label)
	return label


func begin() -> void:
	for thing in _things:
		thing["node"].queue_free()
	_things.clear()
	running = true
	visible = true
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.25)
	_time = 0.0
	_over = -1.0
	_next_car = 1.6                                     # a moment to read the screen first
	_next_star = 0.8
	_stars = 0
	_mine.position = Vector2(CAR_X, LANES[1] - CAR_TALL / 2.0)
	_mine.rotation = 0.0
	_mine.modulate = Color(1, 1, 1)
	_title.text = "RUSH HOUR\nFLIPPERS: UP AND DOWN"
	_count.text = ""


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
	for sky in _sky:                                     # the city goes by
		sky.position.x -= 260.0 * delta
		if sky.position.x <= -1280.0:
			sky.position.x += 2560.0
	if _over >= 0.0:
		_over += delta
		return
	_time += delta
	var lane := clampi(int(MPF.game.player.get("video_lane", 1)), 0, LANES.size() - 1)
	var want: float = LANES[lane] - CAR_TALL / 2.0
	_mine.rotation = clampf((want - _mine.position.y) * 0.004, -0.25, 0.25)       # it tips as it climbs and dives
	_mine.position.y = lerpf(_mine.position.y, want, minf(1.0, delta * 14.0))
	if _time > 2.2:
		_title.text = ""
	_clock.size.x = (size.x - 120.0) * clampf(1.0 - _time / LONG, 0.0, 1.0)
	_count.text = "STARS  %d" % _stars
	var pace := clampf(_time / LONG, 0.0, 1.0)            # it gets faster and busier
	_next_car -= delta
	if _next_car <= 0.0 and _time < LONG - 1.5:
		_spawn("car", lerpf(360.0, 700.0, pace))
		_next_car = lerpf(1.05, 0.5, pace) * randf_range(0.85, 1.2)
	_next_star -= delta
	if _next_star <= 0.0 and _time < LONG - 1.0:
		_spawn("star", lerpf(300.0, 520.0, pace))
		_next_star = randf_range(0.9, 1.6)
	var me := Rect2(_mine.position + Vector2(18.0, 22.0), _mine.size - Vector2(36.0, 44.0))
	for n in range(_things.size() - 1, -1, -1):
		var thing: Dictionary = _things[n]
		var node: Control = thing["node"]
		node.position.x -= float(thing["speed"]) * delta
		if thing["kind"] == "star":
			node.rotation += delta * 3.0
		if node.position.x < -node.size.x - 20.0:
			node.queue_free()
			_things.remove_at(n)
			continue
		var it := Rect2(node.position + node.size * 0.15, node.size * 0.7)
		if not me.intersects(it):
			continue
		if thing["kind"] == "star":
			_stars += 1
			MPF.server.send_event("video_star")
			var pop := create_tween().set_parallel(true)
			pop.tween_property(node, "scale", Vector2.ONE * 2.2, 0.2)
			pop.tween_property(node, "modulate:a", 0.0, 0.2)
			pop.chain().tween_callback(node.queue_free)
			_things.remove_at(n)
		else:
			_finish(false)
			return
	if _time >= LONG:
		_finish(true)


func _spawn(kind: String, speed: float) -> void:
	var lane := randi() % LANES.size()
	for thing in _things:                                # never on top of what has just come out in that lane
		if int(thing["lane"]) == lane and thing["node"].position.x > size.x - 330.0:
			return
	var node := TextureRect.new()
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	if kind == "car":
		if _art.is_empty():
			return
		node.texture = _art[randi() % _art.size()]
		node.flip_h = true                               # the pictures fly right; these come the other way
		node.size = Vector2(96.0 * node.texture.get_width() / float(node.texture.get_height()), 96.0)
	else:
		node.texture = _star_art
		node.modulate = Color(1.0, 0.86, 0.3)
		node.size = Vector2(64.0, 64.0)
	node.pivot_offset = node.size / 2.0
	node.position = Vector2(size.x + 20.0, LANES[lane] - node.size.y / 2.0)
	add_child(node)
	move_child(node, _mine.get_index())                  # under the player's car and the words
	_things.append({"node": node, "lane": lane, "kind": kind, "speed": speed})


func _finish(made_it: bool) -> void:
	_over = 0.0
	if made_it:
		_title.text = "YOU MADE IT!\n%d STARS" % _stars
	else:
		_title.text = "CRASH!\n%d STARS" % _stars
		MPF.server.send_event("video_crash")              # at once, so the game can make the noise
		_mine.modulate = Color(1.0, 0.45, 0.4)
		var spin := create_tween().set_parallel(true)
		spin.tween_property(_mine, "rotation", 5.0, 0.9)
		spin.tween_property(_mine, "position:y", size.y + 80.0, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	var later := create_tween()
	later.tween_interval(1.5)
	later.tween_callback(func() -> void: MPF.server.send_event_with_args("video_done", {"success": 1 if made_it else 0}))
