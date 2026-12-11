extends Control
## What the display does while a super is running: it rises into a calmer, brighter place.
##
## Nothing here strikes or jolts. Each super has a look of its own, in its own colour, drawn as light round
## the edge of the display and faintly across it:
##
##   spiral    arms of light turning slowly about the middle            (the spinners)
##   rings     soft rings opening out from the middle, one after another (the pop bumpers)
##   ribbons   two ribbons of light drifting across, like an aurora      (the slingshots)
##   rays      beams fanning out from the middle in every colour         (combos)
##
## More than one super at once and their looks are added together. A super beginning opens a ring of its
## colour out across the display with a soft glow; the last one ending draws a ring back in. All the while
## the whole display floats: a slow sway and a slow breath. Inside the band at the edge the picture only
## stirs, so the television and every number stay readable.
##
## It is laid over the whole view (slides/hud.gd adds it last and calls `run`). With no super it draws
## nothing and costs nothing.

const LOOKS := ["spiral", "rings", "ribbons", "rays"]

const CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform vec4 on = vec4(0.0);    // how much of each look: spiral, rings, ribbons, rays
uniform vec3 c_spiral : source_color = vec3(0.3, 0.8, 1.0);
uniform vec3 c_rings : source_color = vec3(1.0, 0.35, 0.3);
uniform vec3 c_ribbons : source_color = vec3(0.4, 1.0, 0.5);
uniform vec3 c_rays : source_color = vec3(1.0, 0.9, 0.36);
uniform float ring = 1.0;       // the opening ring: 0 at the middle, 1 gone past the corners
uniform float ring_power = 0.0;
uniform vec3 ring_tint : source_color = vec3(1.0, 0.9, 0.5);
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
	float edge = smoothstep(0.7, 1.0, rim);                // the band round the outside, where it is strongest
	float wide = smoothstep(0.3, 1.0, rim);                // and a faint reach in toward the middle
	float all = clamp(on.x + on.y + on.z + on.w, 0.0, 1.0);

	// each look moves the band in its own way: a turn, a swell, a drift, a split into colours
	vec2 push = vec2(-dir.y, dir.x) * 0.012 * on.x * edge * sin(t * 0.7 + r * 5.0);
	push += dir * 0.007 * on.y * edge * sin(r * 24.0 - t * 2.2);
	push.x += 0.006 * on.z * edge * sin(uv.y * 14.0 + t * 1.4);
	float d = r - ring * 1.25;
	float wave = exp(-d * d * 90.0) * ring_power;
	push += dir * wave * 0.03;
	float split = (0.0004 * all + 0.006 * on.w * edge) + wave * 0.008;
	vec3 col;
	col.r = texture(screen, uv + push + dir * split).r;
	col.g = texture(screen, uv + push).g;
	col.b = texture(screen, uv + push - dir * split).b;

	float mask = edge + wide * wide * 0.16;
	// spiral: three arms turning one way, and a fainter set turning the other
	float spiral = pow(sin(a * 3.0 + r * 13.0 - t * 1.6) * 0.5 + 0.5, 2.0)
			+ 0.4 * pow(sin(a * -5.0 + r * 21.0 - t * 1.1) * 0.5 + 0.5, 3.0);
	// rings: opening out from the middle, one after another
	float rings = pow(sin(r * 22.0 - t * 2.2) * 0.5 + 0.5, 3.0) * 1.3;
	// ribbons: two bands of light that wander up and down as they cross
	float y1 = uv.y - 0.5 - 0.3 * sin(uv.x * 4.0 + t * 0.9);
	float y2 = uv.y - 0.5 + 0.34 * sin(uv.x * 3.0 - t * 0.6 + 1.7);
	float ribbons = (exp(-y1 * y1 * 60.0) + exp(-y2 * y2 * 40.0)) * (0.8 + 0.2 * sin(uv.x * 40.0 + t * 3.0));
	// rays: beams from the middle, slowly fanning, each a colour of its own
	float rays = pow(sin(a * 9.0 + t * 0.5) * 0.5 + 0.5, 2.0) * (0.65 + 0.35 * sin(a * 4.0 - t * 0.8));
	vec3 hue = 0.5 + 0.5 * cos(6.2832 * (vec3(0.0, 0.33, 0.67) + a / 6.2832 * 2.0 - t * 0.12));

	vec3 light = c_spiral * spiral * on.x + c_rings * rings * on.y + c_ribbons * ribbons * on.z
			+ mix(c_rays, hue, 0.45) * rays * on.w * 1.2;
	float breath = 0.85 + 0.15 * sin(t * 1.3);            // the light itself rises and falls, slowly
	float many = on.x + on.y + on.z + on.w;               // several at once: together they are brighter, but not blinding
	col += light * mask * breath / (1.0 + 0.3 * max(many - 1.0, 0.0));
	col += ring_tint * wave * 0.9;
	COLOR = vec4(col, 1.0);
}
"""

var _look: ShaderMaterial
var _lens: ColorRect            # the picture, with the light on it
var _glow: ColorRect            # the soft glow as a super begins
var _on := {}                   # look: how much of it is showing, 0 to 1
var _want := {}                 # look: its colour, for those that should be showing
var _level := 1.0               # how strong it all should be (less over a video mode)
var _ring := 1.0
var _ring_power := 0.0
var _ring_way := 1.0            # 1: opening out. -1: coming back in
var _ring_tint := Color(1.0, 0.9, 0.5)
var _time := 0.0
var extra := Vector2.ZERO       # a shake from elsewhere (slides/storm.gd), added to where the view sits
var _pulse_until := 0.0         # rays for a moment, for something won (`pulse`)
var _pulse_tint := Color(1.0, 0.9, 0.5)
var _view: Control              # what floats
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
	for look in LOOKS:
		_on[look] = 0.0
	var code := Shader.new()
	code.code = CODE
	_look = ShaderMaterial.new()
	_look.shader = code
	_lens = ColorRect.new()
	_lens.color = Color(0, 0, 0, 0)             # nothing at all should the graphics card refuse the shader
	_lens.material = _look
	_lens.position = Vector2(-40.0, -40.0)      # past the view's edge, so the sway never shows where it ends
	_lens.size = view.size + Vector2(80.0, 80.0)
	_lens.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lens.visible = false
	add_child(_lens)
	_glow = ColorRect.new()
	_glow.color = Color(1, 1, 1, 0)
	_glow.position = _lens.position
	_glow.size = _lens.size
	_glow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_glow.material = add
	add_child(_glow)
	view.add_child(self)


## Called every time the display reads the game: the supers running, as look: colour, and how strongly to
## show them. A look not in LOOKS is shown as rays.
func run(looks: Dictionary, level: float = 1.0) -> void:
	var want := {}
	for look in looks:
		want[look if LOOKS.has(look) else "rays"] = looks[look]
	for look in want:
		if not _want.has(look):                  # this one has just begun: its ring opens out
			_bloom(want[look])
	if want.is_empty() and not _want.is_empty():       # the last one is over: a ring comes back in
		_ring = 1.0
		_ring_way = -1.0
		_ring_power = 0.7
	_want = want
	_level = level


## Something was won: a ring of this colour opens out with a glow, and the rays shine for a few seconds.
func pulse(tint: Color, seconds: float = 3.0) -> void:
	_bloom(tint)
	_pulse_until = _time + seconds
	_pulse_tint = tint


func _bloom(tint: Color) -> void:
	_ring = 0.0
	_ring_way = 1.0
	_ring_power = 1.0
	_ring_tint = tint
	_glow.color = Color(tint.r, tint.g, tint.b, 0.0)
	var bloom := create_tween()
	bloom.tween_property(_glow, "color:a", 0.3, 0.25).set_trans(Tween.TRANS_SINE)
	bloom.tween_property(_glow, "color:a", 0.0, 0.9).set_trans(Tween.TRANS_SINE)


func _process(delta: float) -> void:
	if _view == null:
		return
	_time += delta
	var most := 0.0
	var pulsing := _time < _pulse_until and not _want.has("rays")
	for look in LOOKS:
		var wanted: bool = _want.has(look) or (look == "rays" and pulsing)
		_on[look] = move_toward(float(_on[look]), _level if wanted else 0.0, delta * (2.5 if pulsing and look == "rays" else 0.9))     # in and out over a second
		most = maxf(most, float(_on[look]))
	_ring = clampf(_ring + _ring_way * delta * 0.8, 0.0, 1.0)
	if (_ring_way > 0.0 and _ring >= 1.0) or (_ring_way < 0.0 and _ring <= 0.0):
		_ring_power = 0.0
	var busy := most > 0.001 or _ring_power > 0.0 or extra != Vector2.ZERO
	_lens.visible = busy
	if busy:
		_look.set_shader_parameter("on", Vector4(_on["spiral"], _on["rings"], _on["ribbons"], _on["rays"]))
		for look in _want:
			_look.set_shader_parameter("c_" + look, _want[look])
		if pulsing:
			_look.set_shader_parameter("c_rays", _pulse_tint)
		_look.set_shader_parameter("ring", _ring)
		_look.set_shader_parameter("ring_power", _ring_power)
		_look.set_shader_parameter("ring_tint", _ring_tint)
		_look.set_shader_parameter("t", _time)
		# the view floats: a slow sway and a slow breath, a little bigger throughout so no edge ever shows
		var sway := Vector2(sin(_time * 0.9), cos(_time * 1.3)) * 4.0 * most
		var breath := 1.0 + most * (0.012 + 0.004 * sin(_time * 1.1))
		_view.scale = _home_scale * breath
		_view.position = _home + (sway + extra) * _home_scale.x - _view.size * _home_scale * (breath - 1.0) / 2.0
	elif _view.position != _home or _view.scale != _home_scale:
		_view.position = _home
		_view.scale = _home_scale
