extends Control
## The traffic in the sky behind a screen: cars of several kinds with people in them, near and far, fast and
## slow, both ways. A near one is large, quick and sharp; a far one small, slow and hazy. Now and then one
## tears across. The game's screen and the attract screen both start one:
##
##     Traffic.new().start($View, bands, smallest, largest)
##
## `bands` is where sky shows on that screen: [top, bottom, share of the cars] each. It hides the scene's own
## three cars (flyer.gd), which this replaces.

var _bands: Array = []
var _small := 22.0
var _large := 58.0
var _cars: Array = []
var _art: Array = []
var _next := 0.0
var _time := 0.0


func start(view: Control, bands: Array, smallest: float, largest: float) -> void:
	_bands = bands
	_small = smallest
	_large = largest
	for old in ["Car1", "Car2", "Car3"]:
		if view.has_node(old):
			view.get_node(old).visible = false
			view.get_node(old).set_process(false)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	view.add_child(self)
	view.move_child(self, view.get_node("Sky").get_index() + 1)
	for file in ["car_family", "car_sport", "car_bus", "car_scooter", "car_red", "car"]:       # the last has nobody in it: only if it is all there is
		if file == "car" and not _art.is_empty():
			break
		var path := "res://art/%s.png" % file
		if ResourceLoader.exists(path):
			_art.append(load(path))
	for n in range(5):                                    # a sky already busy when the screen opens
		_car(true)


func _car(anywhere: bool = false) -> void:
	if _art.is_empty():
		return
	var art: Texture2D = _art[randi() % _art.size()]
	var depth := randf_range(0.3, 1.0)                    # 1 is nearest
	var pick := randf()
	var band: Array = _bands[0]
	for each in _bands:
		pick -= float(each[2])
		if pick <= 0.0:
			band = each
			break
	var tall := lerpf(_small, _large, depth)
	var wide := tall * art.get_width() / float(art.get_height())
	var way := 1.0 if randf() < 0.58 else -1.0
	var speed := lerpf(70.0, 330.0, depth) * randf_range(0.7, 1.5)
	if randf() < 0.1:                                     # in a hurry
		speed = randf_range(820.0, 1300.0)
	var car := TextureRect.new()
	car.texture = art
	car.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	car.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	car.size = Vector2(wide, tall)
	car.flip_h = way < 0.0                                # the pictures fly to the right
	car.modulate = Color(1, 1, 1, 1).lerp(Color(0.74, 0.86, 0.96, 0.8), 1.0 - depth)
	var y := randf_range(float(band[0]), float(band[1])) - tall * 0.5
	var x := randf_range(0.0, 1920.0) if anywhere else (-wide - 20.0 if way > 0.0 else 1940.0)
	car.position = Vector2(x, y)
	add_child(car)
	var before := 0                                       # far ones are drawn first
	for other in _cars:
		if float(other["depth"]) < depth:
			before += 1
	move_child(car, before)
	_cars.insert(before, {"node": car, "way": way, "speed": speed, "depth": depth, "y": y,
						  "bob": randf_range(1.0, 4.0) * depth, "rate": randf_range(0.8, 2.2), "phase": randf() * TAU})


func _process(delta: float) -> void:
	_time += delta
	_next -= delta
	if _next <= 0.0 and _cars.size() < 11:
		_car()
		_next = randf_range(0.35, 1.8)
	for n in range(_cars.size() - 1, -1, -1):
		var car: Dictionary = _cars[n]
		var node: TextureRect = car["node"]
		node.position.x += float(car["speed"]) * float(car["way"]) * delta
		node.position.y = float(car["y"]) + sin(_time * float(car["rate"]) + float(car["phase"])) * float(car["bob"])
		if node.position.x > 1980.0 or node.position.x < -node.size.x - 60.0:
			node.queue_free()
			_cars.remove_at(n)
