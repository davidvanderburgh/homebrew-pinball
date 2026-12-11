extends Control
## The tilt: the display's glass breaks and falls out of its frame.
##
##   smash(at)   take a picture of the display as it is, crack it from `at` outward, and let the pieces drop
##   mend()      the next ball: what was left behind fades and the display is whole again
##
## The picture is cut into triangles on a crooked grid. For a moment they hang there, cracked, each knocked a
## little out of true; then they fall, the ones nearest the blow first, turning as they go. Behind them is
## a dead screen that says TILT. With no picture to be had (a run with no window) only that screen shows.

const COLS := 9
const ROWS := 5
const HANG := 0.5               # seconds the cracked glass holds before the first piece goes

var _view: Control
var _dark: ColorRect
var _word: Label
var _small: Label
var _cracks: Node2D
var _lines: Array = []          # the cracks: pairs of points
var _shards: Array = []         # each: {node, vel, spin, wait}
var _age := -1.0                # seconds since the blow, or -1 when whole
var _fade: Tween


func start(view: Control, font: Font) -> void:
	_view = view
	size = view.size
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	z_index = 90
	visible = false
	_dark = ColorRect.new()
	_dark.color = Color(0.02, 0.02, 0.05)
	_dark.position = Vector2(-40.0, -40.0)
	_dark.size = size + Vector2(80.0, 80.0)
	_dark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_dark)
	_word = _label(font, 300, Color(1.0, 0.22, 0.18), size.y / 2.0 - 230.0, 340.0, "TILT")
	_small = _label(font, 46, Color(0.8, 0.82, 0.9), size.y / 2.0 + 130.0, 70.0, "NO BONUS FOR THIS BALL")
	_cracks = Node2D.new()
	_cracks.z_index = 2
	_cracks.draw.connect(_draw_cracks)
	add_child(_cracks)
	view.add_child(self)


func _label(font: Font, tall: int, color: Color, y: float, high: float, words: String) -> Label:
	var label := Label.new()
	label.text = words
	label.add_theme_font_override("font", font)
	label.add_theme_font_size_override("font_size", tall)
	label.add_theme_color_override("font_color", color)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.position = Vector2(0.0, y)
	label.size = Vector2(size.x, high)
	label.pivot_offset = label.size / 2.0
	add_child(label)
	return label


func broken() -> bool:
	return visible


func smash(at: Vector2) -> void:
	_clear()
	if _fade:
		_fade.kill()
	modulate.a = 1.0
	visible = true
	_age = 0.0
	_word.scale = Vector2.ONE * 0.6
	_word.rotation = -0.06
	var image := get_viewport().get_texture().get_image()
	if image == null or image.is_empty():
		return
	var area := Rect2i(Rect2(_view.global_position, _view.size * _view.scale)).intersection(Rect2i(Vector2i.ZERO, image.get_size()))
	if area.size.x < 8 or area.size.y < 8:
		return
	var picture := ImageTexture.create_from_image(image.get_region(area))
	var k := Vector2(area.size) / size
	# a grid of points, each knocked off its place, the ones near the blow pulled toward it
	var grid: Array = []
	for row in range(ROWS + 1):
		for col in range(COLS + 1):
			var p := Vector2(size.x * col / COLS, size.y * row / ROWS)
			if col > 0 and col < COLS:
				p.x += randf_range(-0.38, 0.38) * size.x / COLS
			if row > 0 and row < ROWS:
				p.y += randf_range(-0.38, 0.38) * size.y / ROWS
			grid.append(p)
	for row in range(ROWS):
		for col in range(COLS):
			var a: Vector2 = grid[row * (COLS + 1) + col]
			var b: Vector2 = grid[row * (COLS + 1) + col + 1]
			var c: Vector2 = grid[(row + 1) * (COLS + 1) + col + 1]
			var d: Vector2 = grid[(row + 1) * (COLS + 1) + col]
			if (row + col) % 2 == 0:
				_shard([a, b, c], picture, k, at)
				_shard([a, c, d], picture, k, at)
			else:
				_shard([a, b, d], picture, k, at)
				_shard([b, c, d], picture, k, at)
	_cracks.queue_redraw()


func _shard(corners: Array, picture: Texture2D, k: Vector2, at: Vector2) -> void:
	var middle: Vector2 = (corners[0] + corners[1] + corners[2]) / 3.0
	var piece := Polygon2D.new()
	piece.texture = picture
	piece.polygon = PackedVector2Array([corners[0] - middle, corners[1] - middle, corners[2] - middle])
	piece.uv = PackedVector2Array([corners[0] * k, corners[1] * k, corners[2] * k])
	piece.position = middle
	piece.rotation = randf_range(-0.012, 0.012)          # cracked: nothing quite lines up any more
	piece.z_index = 1
	add_child(piece)
	var away := (middle - at).normalized()
	_shards.append({"node": piece, "vel": away * randf_range(60.0, 260.0) + Vector2(0.0, randf_range(-260.0, 0.0)),
			"spin": randf_range(-5.0, 5.0), "wait": HANG + middle.distance_to(at) / 1500.0 + randf_range(0.0, 0.25)})
	for n in range(3):
		_lines.append([corners[n], corners[(n + 1) % 3]])


func mend() -> void:
	if not visible:
		return
	_clear()
	if _fade:
		_fade.kill()
	_fade = create_tween()
	_fade.tween_property(self, "modulate:a", 0.0, 0.5)
	_fade.tween_callback(hide)


func _clear() -> void:
	for shard in _shards:
		shard["node"].queue_free()
	_shards.clear()
	_lines.clear()
	_age = -1.0
	_cracks.queue_redraw()


func _process(delta: float) -> void:
	if _age < 0.0:
		return
	_age += delta
	if _age < HANG + 0.6:
		_cracks.queue_redraw()
	# TILT swells and rocks slowly on the dead screen
	_word.scale = _word.scale.lerp(Vector2.ONE * (1.0 + 0.03 * sin(_age * 2.0)), minf(1.0, delta * 3.0))
	_word.rotation = -0.04 + 0.02 * sin(_age * 1.3)
	var left: Array = []
	for shard in _shards:
		var piece: Polygon2D = shard["node"]
		if _age >= float(shard["wait"]):
			shard["vel"] += Vector2(0.0, 2400.0) * delta
			piece.position += shard["vel"] * delta
			piece.rotation += float(shard["spin"]) * delta
		if piece.position.y > size.y + 400.0:
			piece.queue_free()
		else:
			left.append(shard)
	_shards = left


func _draw_cracks() -> void:
	if _age < 0.0 or _age > HANG + 0.6:
		return
	var light := clampf(1.0 - (_age - HANG) / 0.6, 0.0, 1.0) * minf(1.0, _age * 12.0)
	for line in _lines:
		_cracks.draw_line(line[0], line[1], Color(1.0, 1.0, 1.0, 0.85 * light), 2.5, true)
