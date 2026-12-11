extends Control
## What the display does while a super is running: it goes somewhere else.
##
##   - it opens with a bang: a white flash, a shock ring that bends the whole picture as it crosses it,
##     a hard shake and a volley of lightning;
##   - while it runs a band round the edge of the display swims and swirls in the super's colours, the
##     picture splits into its colours toward the edges, everything sways and breathes, and lightning
##     strikes every second or so, each strike a flash and a jolt;
##   - it closes with the ring coming back in.
## Inside that band the picture only stirs, so the television and every number stay readable.
##
## It is laid over the whole view (slides/hud.gd adds it last and calls `run`) and moves the view itself
## for the shakes. With no super it draws nothing and costs nothing.

const CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform float power = 0.0;      // 0: no super. 1: one is running
uniform float ring = 1.0;       // the shock ring: 0 at the middle, 1 gone past the corners
uniform float ring_power = 0.0;
uniform float kick = 0.0;       // a lightning strike just now: 1, falling to 0
uniform vec3 tint : source_color = vec3(1.0, 0.85, 0.3);
uniform float t = 0.0;

void fragment() {
	vec2 uv = SCREEN_UV;
	vec2 c = uv - vec2(0.5);
	c.x *= 2.0;                                           // the view is twice as wide as it is tall
	float r = length(c);
	float a = atan(c.y, c.x);
	vec2 dir = c / max(r, 0.0001);
	dir.x *= 0.5;
	vec2 q = abs(uv - vec2(0.5)) * 2.0;
	float rim = pow(pow(q.x, 4.0) + pow(q.y, 4.0), 0.25);     // 0 in the middle, 1 along every edge
	float edge = smoothstep(0.74, 1.0, rim);                // the band round the outside, where it is strongest
	float wide = smoothstep(0.35, 1.0, rim);               // and a faint reach in toward the middle
	// the band swims and turns about the middle; the rest only stirs, so every word stays readable
	vec2 push = vec2(sin(uv.y * 31.0 + t * 3.1), cos(uv.x * 23.0 - t * 2.6)) * power * (0.0006 + 0.006 * edge);
	push += vec2(-dir.y, dir.x) * 0.012 * power * edge * sin(t * 0.9 + r * 6.0);
	// the shock ring bends what it crosses
	float d = r - ring * 1.25;
	float wave = exp(-d * d * 160.0) * ring_power;
	push += dir * wave * 0.07;
	// a strike tears the picture sideways for a moment
	push.x += kick * 0.006 * sin(uv.y * 140.0 + t * 70.0);
	float split = (0.0006 + 0.0012 * wide + 0.006 * edge) * power + wave * 0.02 + kick * 0.003;
	vec3 col;
	col.r = texture(screen, uv + push + dir * split).r;
	col.g = texture(screen, uv + push).g;
	col.b = texture(screen, uv + push - dir * split).b;
	// the rim itself: two sets of arms turning against each other, in every colour, leaning to the super's own
	float arms = (sin(a * 6.0 + r * 16.0 - t * 4.2) * 0.5 + 0.5) * (sin(a * -4.0 + r * 29.0 + t * 2.4) * 0.5 + 0.5);
	vec3 hue = 0.5 + 0.5 * cos(6.2832 * (vec3(0.0, 0.33, 0.67) + r * 1.1 - t * 0.22 + a / 6.2832));
	vec3 glow = mix(tint, hue, 0.5) * (arms * 1.5 + 0.12);
	col += glow * (edge * 1.1 + wide * wide * 0.12) * power;
	col += mix(tint, vec3(1.0), 0.4) * wave * 1.4;
	col += vec3(1.0) * kick * 0.12;
	COLOR = vec4(col, 1.0);
}
"""

var _look: ShaderMaterial
var _lens: ColorRect            # the picture, bent
var _white: ColorRect           # the bang
var _bolts: Node2D
var _strikes: Array = []        # each: {points, branch, left, life}
var _on := false
var _power := 0.0               # where the effect is now
var _level := 1.0               # how strong it should be while it runs (less over a video mode)
var _ring := 1.0
var _ring_power := 0.0
var _ring_way := 1.0            # 1: opening out. -1: coming back in
var _kick := 0.0
var _jolt := 0.0                # the shake left over from the last bang or strike
var _next := 0.0                # seconds until the next strike
var _time := 0.0
var _tint := Color(1.0, 0.85, 0.3)
var _tints: Array = []
var _view: Control              # what is shaken
var _home := Vector2.ZERO
var _home_scale := Vector2.ONE


func start(view: Control) -> void:
	_view = view
	_home = view.position
	_home_scale = view.scale
	position = Vector2.ZERO
	size = view.size
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	z_index = 80
	var code := Shader.new()
	code.code = CODE
	_look = ShaderMaterial.new()
	_look.shader = code
	_lens = ColorRect.new()
	_lens.color = Color(0, 0, 0, 0)             # nothing at all should the graphics card refuse the shader
	_lens.material = _look
	_lens.position = Vector2(-40.0, -40.0)      # past the view's edge, so a shake never shows where it ends
	_lens.size = view.size + Vector2(80.0, 80.0)
	_lens.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lens.visible = false
	add_child(_lens)
	_bolts = Node2D.new()
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_bolts.material = add
	_bolts.draw.connect(_draw_bolts)
	add_child(_bolts)
	_white = ColorRect.new()
	_white.color = Color(1, 1, 1, 0)
	_white.position = _lens.position
	_white.size = _lens.size
	_white.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_white)
	view.add_child(self)


## Called every time the display reads the game: is a super running, in which colours, and how strongly to show it.
func run(on: bool, tints: Array, level: float = 1.0) -> void:
	_tints = tints
	_level = level
	if on and not _on:
		_bang(1.0)
		_next = 0.5
	elif _on and not on:
		_ring = 1.0                              # the ring comes back in
		_ring_way = -1.0
		_ring_power = 0.8
		_jolt = maxf(_jolt, 10.0)
	_on = on


func _bang(size: float) -> void:
	_ring = 0.0
	_ring_way = 1.0
	_ring_power = size
	_jolt = maxf(_jolt, 34.0 * size)
	_white.color.a = 0.85 * size
	for n in range(4):
		_strike()


func _process(delta: float) -> void:
	if _view == null:
		return
	_time += delta
	_power = move_toward(_power, _level if _on else 0.0, delta * (2.5 if _on else 1.6))
	_ring = clampf(_ring + _ring_way * delta * 1.25, 0.0, 1.0)
	if (_ring_way > 0.0 and _ring >= 1.0) or (_ring_way < 0.0 and _ring <= 0.0):
		_ring_power = 0.0
	_kick = maxf(0.0, _kick - delta * 5.0)
	_jolt = maxf(0.0, _jolt - delta * maxf(30.0, _jolt * 4.0))
	_white.color.a = maxf(0.0, _white.color.a - delta * 2.6)
	if not _tints.is_empty():                   # with two supers at once the colour goes from one to the other
		var to: Color = _tints[int(_time / 1.6) % _tints.size()]
		_tint = _tint.lerp(to, minf(1.0, delta * 3.0))
	if _on:
		_next -= delta
		if _next <= 0.0:
			_next = randf_range(0.5, 1.6)
			_strike()
			if randf() < 0.35:
				_strike()
			_kick = 1.0
			_jolt = maxf(_jolt, 9.0 * _level)
			_white.color.a = maxf(_white.color.a, 0.12 * _level)
	var busy := _power > 0.001 or _ring_power > 0.0 or _kick > 0.0
	_lens.visible = busy
	if busy:
		_look.set_shader_parameter("power", _power)
		_look.set_shader_parameter("ring", _ring)
		_look.set_shader_parameter("ring_power", _ring_power)
		_look.set_shader_parameter("kick", _kick)
		_look.set_shader_parameter("tint", _tint)
		_look.set_shader_parameter("t", _time)
	# the view itself: a slow sway and a breath while it runs, a jolt on every bang and strike
	var sway := Vector2(sin(_time * 1.7), cos(_time * 2.3)) * 3.0 * _power
	var shake := Vector2(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0)) * _jolt
	var breath := 1.0 + _power * (0.009 + 0.004 * sin(_time * 2.9))       # a little bigger throughout, so the sway never shows an edge
	if busy or _jolt > 0.0:
		_view.scale = _home_scale * breath
		_view.position = _home + (sway + shake) * _home_scale.x - _view.size * _home_scale * (breath - 1.0) / 2.0
	elif _view.position != _home:
		_view.position = _home
		_view.scale = _home_scale
	for strike in _strikes:
		strike["left"] -= delta
	_strikes = _strikes.filter(func(s: Dictionary) -> bool: return s["left"] > 0.0)
	_bolts.queue_redraw()


## A bolt from the top of the display down one side of it, forking once on the way.
func _strike() -> void:
	var side := -1.0 if randf() < 0.5 else 1.0
	var from := Vector2(size.x / 2.0 + side * randf_range(180.0, 940.0), -20.0)
	var to := Vector2(size.x / 2.0 + side * randf_range(520.0, 950.0), randf_range(size.y * 0.45, size.y + 20.0))
	var points := _jag(from, to, 150.0)
	var at := randi_range(points.size() / 3, points.size() * 2 / 3)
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
	for strike in _strikes:
		var left: float = strike["left"] / strike["life"]
		var flicker := 1.0 if int(_time * 60.0) % 3 != 0 else 0.35      # a bolt stutters as it dies
		var glow := Color(_tint.r, _tint.g, _tint.b, 0.4 * left * flicker)
		var core := Color(1.0, 1.0, 1.0, minf(1.0, left * 1.6) * flicker)
		for line in [strike["points"], strike["branch"]]:
			var thin: bool = line == strike["branch"]
			_bolts.draw_polyline(line, glow, 12.0 if thin else 22.0, true)
			_bolts.draw_polyline(line, core, 2.5 if thin else 4.5, true)
