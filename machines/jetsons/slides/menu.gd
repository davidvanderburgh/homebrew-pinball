extends Control
## Choose your episode: a ring of television cards that glides sideways, the
## chosen one large in the middle and playing its clip, its neighbours smaller
## and darker either side.
##
## hud.gd calls show_menu(menu, pick, variant) with the picker's values:
## menu is "WHO:TITLE|colour|blurb/TITLE|colour|blurb;WHO:...", pick the
## character and variant which of their episodes. When the menu comes up the
## machine tunes in: every card shows static while the ring spins, then the
## static clears on the episode it lands on (the picker draws it at random, so
## no episode is favoured). After that each flipper press glides one card.
##
## A card shows the episode's thumbnail (res://thumbs/<name>.png, made by
## tools/media/thumbs.py) and, once the ring has settled on it, loops the first
## scene of its clip (res://clips/<name>/episode.ogv). <name> is the title in
## lower case with _ for spaces.

const CARD := Vector2(264, 356)       # a card, as drawn (art/card.png is 606 x 816)
const STEP := 236.0                   # from one card's middle to the next
const BIG := 1.14                     # the chosen card's size; the others are SMALL
const SMALL := 0.78
const GLIDE := 0.38                   # seconds one step takes
const SPIN := 1.7                     # seconds the opening spin takes (the picker locks the flippers for 1.8)
const TURNS := 1                      # times round the ring the spin goes before it lands
const STATIC := """shader_type canvas_item;
float grain(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void fragment() {
	float t = floor(TIME * 24.0);
	float snow = grain(floor(UV * vec2(96.0, 76.0)) + t);
	float band = smoothstep(0.0, 0.12, abs(fract(UV.y * 1.5 - TIME * 1.7) - 0.5) - 0.3);
	float line = 0.85 + 0.15 * sin(UV.y * 260.0);
	COLOR = vec4(vec3(mix(0.12, 1.0, snow) * mix(0.55, 1.0, band) * line), COLOR.a);
}"""
const LOOP := 5.9                     # seconds of the clip the chosen card repeats (its first scene)
const HOW := "FLIPPERS CHOOSE  -  BOTH TOGETHER LOCK IN  -  LAUNCH TO START"
const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const ART := 606.0                    # card.png's width; SCREEN and PLATE are measured on it
const SCREEN := Rect2(50, 156, 504, 402)
const PLATE := Rect2(66, 594, 476, 152)

var at := 0.0                         # where the ring is, in cards: 3.0 has card 3 in the middle

var _menu := ""
var _cards: Array[Control] = []
var _info: Array[Dictionary] = []     # per card: who, title, name, color, blurb, pick, variant
var _chosen := -1                     # the card the picker says is chosen
var _named := -1                      # the card whose name and blurb are showing
var _fresh := true                    # the menu has just come up: spin
var _title_text := "Choose your episode"
var _how_text := HOW
var _locked := false                  # the choice is locked in: the neighbours go dark, the help line says launch
var _tuning := false                  # the opening spin is on: static on every card, no names
var _snow: ShaderMaterial
var _move: Tween
var _time := 0.0
var _settle := 0.0                    # seconds until the chosen card starts its clip
var _video: VideoStreamPlayer
var _hole: Control                    # holds the video, clipped to the card's screen

@onready var _strip: Control = $Strip
@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")
@onready var _frame: Texture2D = load("res://art/card.png")


func _ready() -> void:
	var shader := Shader.new()
	shader.code = STATIC
	_snow = ShaderMaterial.new()
	_snow.shader = shader
	var by := CARD.x / ART
	_hole = Control.new()
	_hole.clip_contents = true
	_hole.position = SCREEN.position * by
	_hole.size = SCREEN.size * by
	_video = VideoStreamPlayer.new()
	_video.expand = true
	_video.size = Vector2(_hole.size.y * 4.0 / 3.0, _hole.size.y)          # the clips are 4:3
	_video.position = Vector2((_hole.size.x - _video.size.x) / 2.0, 0)
	_video.finished.connect(_again)
	_hole.add_child(_video)
	visibility_changed.connect(_shown_or_hidden)


func show_menu(menu: String, pick: int, variant: int) -> void:
	if menu != _menu:
		_build(menu)
	if _info.is_empty():
		return
	var index := 0
	for n in range(_info.size()):
		if _info[n]["pick"] == pick and _info[n]["variant"] == variant:
			index = n
	if _fresh:
		_fresh = false
		_chosen = index
		_spin(index)
	elif index != _chosen:
		_chosen = index
		_go(index)


## Build the cards ahead of showing them (the intro does, under its opening flash), so the menu arrives without a pause.
func prepare(menu: String) -> void:
	if menu != "" and menu != _menu:
		_build(menu)


## A plain list to choose from, with no opening spin: attract's challenge menu. `menu` has one entry per card.
func show_list(menu: String, index: int, title: String, how: String) -> void:
	_title_text = title
	_how_text = how
	if menu != _menu:
		_build(menu)
	if _info.is_empty():
		return
	index = clampi(index, 0, _info.size() - 1)
	if _fresh:
		_fresh = false
		_chosen = index
		at = float(index)
		_named = -1
		_settle = 0.4
		_words()
		$How.visible = true
		$Count.visible = true
	elif index != _chosen:
		_chosen = index
		_go(index)


func _shown_or_hidden() -> void:
	if not is_visible_in_tree():
		_fresh = true
		_quiet()


func _process(delta: float) -> void:
	if _cards.is_empty():
		return
	_time += delta
	_lay_out()
	if _settle > 0.0:
		_settle -= delta
		if _settle <= 0.0:
			_play()
	elif _video.is_playing() and _video.stream_position > LOOP:
		_again()


## Put every card where `at` says: the ring wraps, so the last card sits left of the first.
func _lay_out() -> void:
	var count := _cards.size()
	var middle := _strip.size.x / 2.0 - CARD.x / 2.0
	for n in range(count):
		var off := wrapf(n - at, -count / 2.0, count / 2.0)
		var near := clampf(1.0 - absf(off), 0.0, 1.0)
		var card := _cards[n]
		card.visible = absf(off) < 3.0
		card.position = Vector2(middle + off * STEP, lerpf(22.0, 0.0, near))
		card.scale = Vector2.ONE * lerpf(SMALL, BIG, near)
		var light := lerpf(clampf(0.72 - 0.17 * absf(off), 0.3, 0.6), 1.0, near)    # solid, darker further out
		if _locked:
			light = lerpf(0.22, 1.0, near)
		card.modulate = Color(light, light, minf(light * 1.15, 1.0), 1.0)
		card.z_index = 10 if absf(off) < 0.5 else 0
		var pulsing := n == _chosen and near > 0.95
		card.get_node("Bar").modulate.a = (0.75 + 0.25 * sin(_time * 5.0)) if pulsing else 1.0
	$Back.position.x = -150.0 + 90.0 * cos(at * TAU / count)                  # the backdrop drifts behind
	var front := posmod(roundi(at), count)
	if front != _named and not _tuning:
		_named = front
		var info := _info[front]
		$Who.text = info["who"]
		$Who.add_theme_color_override("font_color", info["color"])
		$Blurb.text = info["blurb"]
		$Count.text = "%d OF %d" % [front + 1, count]


func _build(menu: String) -> void:
	_menu = menu
	_quiet()
	for card in _cards:
		card.queue_free()
	_cards.clear()
	_info.clear()
	_chosen = -1
	_named = -1
	var rows := menu.split(";", false)
	for pick in range(rows.size()):
		var parts := rows[pick].split(":")
		if parts.size() < 2:
			continue
		var episodes := parts[1].split("/")
		for variant in range(episodes.size()):
			var bits := episodes[variant].split("|")
			var info := {"who": parts[0], "title": bits[0], "pick": pick, "variant": variant,
				"name": bits[0].to_lower().replace(" ", "_"),
				"color": Color.html(bits[1]) if bits.size() > 1 else CREAM,
				"blurb": bits[2] if bits.size() > 2 else ""}
			_info.append(info)
			_cards.append(_card(info))


func _card(info: Dictionary) -> Control:
	var card := Control.new()
	card.size = CARD
	card.pivot_offset = CARD / 2.0
	var by := CARD.x / ART
	var screen := Rect2(SCREEN.position * by, SCREEN.size * by)
	var plate := Rect2(PLATE.position * by, PLATE.size * by)
	# the thumbnail sits behind the hole in the card's screen
	var glass := ColorRect.new()
	glass.color = Color(0.04, 0.08, 0.22)
	glass.position = screen.position
	glass.size = screen.size
	card.add_child(glass)
	var shot := TextureRect.new()
	var path := "res://thumbs/%s.png" % info["name"]
	if ResourceLoader.exists(path):
		shot.texture = load(path)
	shot.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shot.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	shot.clip_contents = true
	shot.position = screen.position
	shot.size = screen.size
	card.add_child(shot)
	var snow := ColorRect.new()            # static, while the machine is tuning in
	snow.name = "Static"
	snow.material = _snow
	snow.position = screen.position
	snow.size = screen.size
	snow.visible = _tuning
	card.add_child(snow)
	var frame := TextureRect.new()
	frame.name = "Frame"
	frame.texture = _frame
	frame.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	frame.size = CARD
	card.add_child(frame)
	# on the cream name plate: the title, over a bar in the episode's colour
	var title := Label.new()
	title.text = info["title"]
	title.add_theme_font_override("font", _font)
	title.add_theme_font_size_override("font_size", 19)
	title.add_theme_color_override("font_color", NAVY)
	title.add_theme_constant_override("line_spacing", -4)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.position = plate.position + Vector2(4, 0)
	title.size = plate.size - Vector2(8, 10)
	card.add_child(title)
	var bar := ColorRect.new()
	bar.name = "Bar"
	bar.color = info["color"]
	bar.position = Vector2(plate.position.x + 16, plate.end.y - 11)
	bar.size = Vector2(plate.size.x - 32, 5)
	card.add_child(bar)
	_strip.add_child(card)
	return card


## The choice is locked in (both flippers, or nobody touched them): say so, and what starts it.
func lock(on: bool) -> void:
	if on == _locked or _tuning:
		return
	_locked = on
	_words()
	if on:
		$Land.color.a = 0.6
		create_tween().tween_property($Land, "color:a", 0.0, 0.35)


func _words() -> void:
	$Title.text = "Tonight's episode" if _locked else _title_text
	$How.text = "LOCKED IN   -   LAUNCH THE BALL TO START" if _locked else _how_text
	$How.add_theme_color_override("font_color", Color(1.0, 0.62, 0.2) if _locked else Color(0.36, 0.85, 0.9))


## Glide to card `index` the short way round.
func _go(index: int) -> void:
	var count := _cards.size()
	_glide(at + wrapf(index - at, -count / 2.0, count / 2.0), GLIDE, Tween.TRANS_CUBIC)


## The opening spin: a few times round the ring, slowing, to land on card `index`.
func _spin(index: int) -> void:
	var count := _cards.size()
	at = index - TURNS * count - count / 2.0
	_tune(true)
	_glide(float(index), SPIN, Tween.TRANS_QUART)
	_move.tween_callback(_tune.bind(false))


## Tuning in: static on every screen and no names, so it is plain the machine is choosing. Off: the
## static clears with a flash and the episode it landed on is named.
func _tune(on: bool) -> void:
	_tuning = on
	for card in _cards:
		var snow: ColorRect = card.get_node("Static")
		snow.visible = true
		snow.modulate.a = 1.0
		if not on:
			var clear := create_tween()
			clear.tween_property(snow, "modulate:a", 0.0, 0.25)
			clear.tween_callback(snow.hide)
	if on:
		_locked = false
		$Title.text = "Tuning in..."
	else:
		_words()
	$How.visible = not on
	$Count.visible = not on
	if on:
		$Who.text = ""
		$Blurb.text = "The set is picking where you start"
	else:
		_named = -1                                   # name the one it landed on
		$Land.color.a = 0.8
		create_tween().tween_property($Land, "color:a", 0.0, 0.4)


func _glide(to: float, seconds: float, curve: Tween.TransitionType) -> void:
	_quiet()
	if _move:
		_move.kill()
	_move = create_tween().set_trans(curve).set_ease(Tween.EASE_OUT)
	_move.tween_property(self, "at", to, seconds)
	_settle = seconds + 0.25


# ---- the chosen card's clip ----
func _quiet() -> void:
	_settle = 0.0
	if _video == null:
		return
	_video.stop()
	_video.stream = null
	if _hole.get_parent():
		_hole.get_parent().remove_child(_hole)


func _play() -> void:
	if _chosen < 0 or _chosen >= _cards.size():
		return
	var path := "res://clips/%s/episode.ogv" % _info[_chosen]["name"]
	if not FileAccess.file_exists(path):
		return
	var card := _cards[_chosen]
	card.add_child(_hole)
	card.move_child(_hole, card.get_node("Frame").get_index())        # over the thumbnail, under the frame
	var video := VideoStreamTheora.new()
	video.file = path
	_video.stream = video
	_video.play()
	_hole.modulate.a = 0.0
	create_tween().tween_property(_hole, "modulate:a", 1.0, 0.35)


func _again() -> void:
	if _video.stream:
		_video.stop()
		_video.play()
