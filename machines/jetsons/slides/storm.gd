extends Control
## Trouble: lightning down both sides of the display, a flash and a hard shake. For a tilt warning and a tilt.
##
##   strike(power, seconds, tint)   a volley now, then more strikes for `seconds`; `power` 0 to 1 is how hard
##
## It draws the bolts and the flash itself. The shake it only works out (`offset`): slides/warp.gd, which
## owns where the view sits, adds it.

var offset := Vector2.ZERO      # how far the view should be thrown this frame
var _bolts: Node2D
var _white: ColorRect
var _strikes: Array = []        # each: {points, branch, left, life}
var _jolt := 0.0
var _left := 0.0                # seconds of storm still to come
var _next := 0.0
var _power := 1.0
var _tint := Color(1.0, 0.3, 0.2)
var _time := 0.0


func start(view: Control) -> void:
	size = view.size
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	z_index = 95
	_white = ColorRect.new()
	_white.color = Color(1, 1, 1, 0)
	_white.position = Vector2(-40.0, -40.0)
	_white.size = size + Vector2(80.0, 80.0)
	_white.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_white)
	_bolts = Node2D.new()
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_bolts.material = add
	_bolts.draw.connect(_draw_bolts)
	add_child(_bolts)
	view.add_child(self)


func strike(power: float, seconds: float, tint: Color = Color(1.0, 0.3, 0.2)) -> void:
	_power = clampf(power, 0.1, 1.0)
	_left = seconds
	_next = randf_range(0.1, 0.25)
	_tint = tint
	_hit(1.0)
	for n in range(1 + int(3.0 * _power)):
		_bolt()


func _hit(size_: float) -> void:
	_jolt = maxf(_jolt, 36.0 * _power * size_)
	var flash := _tint.lerp(Color.WHITE, 0.7)
	_white.color = Color(flash.r, flash.g, flash.b, maxf(_white.color.a, 0.7 * _power * size_))


func _process(delta: float) -> void:
	_time += delta
	if _left > 0.0:
		_left -= delta
		_next -= delta
		if _next <= 0.0:
			_next = randf_range(0.12, 0.4)
			_bolt()
			if randf() < 0.4:
				_bolt()
			_hit(0.4)
	_jolt = maxf(0.0, _jolt - delta * maxf(30.0, _jolt * 4.0))
	offset = Vector2(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0)) * _jolt
	_white.color.a = maxf(0.0, _white.color.a - delta * 3.0)
	if _strikes.is_empty():
		return
	for strike_ in _strikes:
		strike_["left"] -= delta
	_strikes = _strikes.filter(func(s: Dictionary) -> bool: return s["left"] > 0.0)
	_bolts.queue_redraw()


## A bolt from the top of the display down one side of it, forking once on the way.
func _bolt() -> void:
	var side := -1.0 if randf() < 0.5 else 1.0
	var from := Vector2(size.x / 2.0 + side * randf_range(120.0, 940.0), -20.0)
	var to := Vector2(size.x / 2.0 + side * randf_range(300.0, 950.0), randf_range(size.y * 0.45, size.y + 20.0))
	var points := _jag(from, to, 150.0)
	var at := randi_range(int(points.size() / 3.0), int(points.size() * 2.0 / 3.0))
	var fork_to: Vector2 = points[at] + Vector2(side * randf_range(-260.0, 120.0), randf_range(120.0, 320.0))
	var life := randf_range(0.14, 0.26)
	_strikes.append({"points": points, "branch": _jag(points[at], fork_to, 70.0), "left": life, "life": life})


## A crooked line between two points: each half is pushed sideways, and each half of that, and so on.
func _jag(from: Vector2, to: Vector2, reach: float) -> PackedVector2Array:
	var points: Array = [from, to]
	while reach > 6.0:
		var more: Array = []
		for n in range(points.size() - 1):
			var a: Vector2 = points[n]
			var b: Vector2 = points[n + 1]
			var across := (b - a).orthogonal().normalized()
			more.append(a)
			more.append((a + b) / 2.0 + across * randf_range(-reach, reach))
		more.append(points[points.size() - 1])
		points = more
		reach *= 0.5
	return PackedVector2Array(points)


func _draw_bolts() -> void:
	for strike_ in _strikes:
		var left: float = strike_["left"] / strike_["life"]
		var flicker := 1.0 if int(_time * 60.0) % 3 != 0 else 0.35      # a bolt stutters as it dies
		var glow := Color(_tint.r, _tint.g, _tint.b, 0.45 * left * flicker)
		var core := Color(1.0, 1.0, 1.0, minf(1.0, left * 1.6) * flicker)
		_bolts.draw_polyline(strike_["points"], glow, 22.0, true)
		_bolts.draw_polyline(strike_["points"], core, 4.5, true)
		_bolts.draw_polyline(strike_["branch"], glow, 12.0, true)
		_bolts.draw_polyline(strike_["branch"], core, 2.5, true)
