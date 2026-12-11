extends Control
## An episode is won: the display throws a party.
##
##   win(color)   confetti from two cannons in the bottom corners and a shower from above, in the episode's
##                colour and gold, and a run of fireworks across the sky
##
## Everything is drawn here, over the whole view, and is gone a few seconds later.

const GRAVITY := 620.0

var _paper: Array = []          # confetti: {pos, vel, turn, spin, flip, size, color, left}
var _sparks: Array = []         # fireworks: {pos, vel, color, left, life}
var _due: Array = []            # fireworks still to go up: {at, where, color}
var _time := 0.0
var _lights: Node2D


func start(view: Control) -> void:
	size = view.size
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	z_index = 70
	_lights = Node2D.new()
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_lights.material = add
	_lights.draw.connect(_draw_sparks)
	add_child(_lights)
	view.add_child(self)


func win(color: Color) -> void:
	var colors := [color, color.lerp(Color.WHITE, 0.5), Color(1.0, 0.86, 0.3), Color(1.0, 0.97, 0.84), Color(0.45, 0.9, 0.92), Color(1.0, 0.42, 0.35)]
	for n in range(150):                               # the two cannons
		var left_side := n % 2 == 0
		var aim := randf_range(-1.35, -0.75) if left_side else randf_range(-2.4, -1.8)
		_piece(Vector2(40.0 if left_side else size.x - 40.0, size.y + 10.0),
				Vector2.from_angle(aim) * randf_range(900.0, 1900.0), colors.pick_random(), randf_range(0.0, 0.25))
	for n in range(110):                               # and the shower
		_piece(Vector2(randf_range(0.0, size.x), randf_range(-260.0, -20.0)),
				Vector2(randf_range(-60.0, 60.0), randf_range(80.0, 320.0)), colors.pick_random(), randf_range(0.0, 0.9))
	for n in range(7):
		_due.append({"at": _time + 0.15 + 0.33 * n, "where": Vector2(randf_range(0.12, 0.88) * size.x, randf_range(0.12, 0.5) * size.y),
				"color": colors[n % colors.size()]})


func _piece(pos: Vector2, vel: Vector2, color: Color, wait: float) -> void:
	_paper.append({"pos": pos, "vel": vel, "turn": randf_range(0.0, TAU), "spin": randf_range(-9.0, 9.0),
			"flip": randf_range(0.0, TAU), "size": Vector2(randf_range(10.0, 20.0), randf_range(18.0, 34.0)),
			"color": color, "left": 5.0, "wait": wait})


func _process(delta: float) -> void:
	_time += delta
	if _paper.is_empty() and _sparks.is_empty() and _due.is_empty():
		return
	var later: Array = []
	for rocket in _due:
		if _time < float(rocket["at"]):
			later.append(rocket)
			continue
		for n in range(54):                            # it bursts
			var life := randf_range(0.7, 1.3)
			_sparks.append({"pos": rocket["where"], "vel": Vector2.from_angle(randf_range(0.0, TAU)) * randf_range(120.0, 620.0),
					"color": rocket["color"], "left": life, "life": life})
	_due = later
	var kept: Array = []
	for p in _paper:
		if float(p["wait"]) > 0.0:
			p["wait"] -= delta
			kept.append(p)
			continue
		p["vel"] = p["vel"] * (1.0 - 1.6 * delta) + Vector2(sin(_time * 3.0 + float(p["flip"])) * 240.0, GRAVITY) * delta      # paper: it slows, and wanders as it falls
		p["pos"] += p["vel"] * delta
		p["turn"] += float(p["spin"]) * delta
		p["flip"] += 7.0 * delta
		p["left"] -= delta
		if float(p["left"]) > 0.0 and p["pos"].y < size.y + 60.0:
			kept.append(p)
	_paper = kept
	var alight: Array = []
	for s in _sparks:
		s["vel"] = s["vel"] * (1.0 - 2.2 * delta) + Vector2(0.0, 260.0) * delta
		s["pos"] += s["vel"] * delta
		s["left"] -= delta
		if float(s["left"]) > 0.0:
			alight.append(s)
	_sparks = alight
	queue_redraw()
	_lights.queue_redraw()


func _draw() -> void:
	for p in _paper:
		if float(p["wait"]) > 0.0:
			continue
		var color: Color = p["color"]
		var face := cos(float(p["flip"]))               # it turns over as it falls: wide, edge on, wide
		color = color.darkened(0.25) if face < 0.0 else color
		color.a = minf(1.0, float(p["left"]))
		draw_set_transform(p["pos"], p["turn"], Vector2(maxf(0.12, absf(face)), 1.0))
		draw_rect(Rect2(-p["size"] / 2.0, p["size"]), color)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


func _draw_sparks() -> void:
	for s in _sparks:
		var part: float = float(s["left"]) / float(s["life"])
		var color: Color = s["color"]
		var tail: Vector2 = s["pos"] - s["vel"] * 0.05
		_lights.draw_line(tail, s["pos"], Color(color.r, color.g, color.b, part), 5.0, true)
		_lights.draw_circle(s["pos"], 3.0 + 3.0 * part, Color(1.0, 1.0, 1.0, part))
