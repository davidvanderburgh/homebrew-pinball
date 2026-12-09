extends Control
## Choose your episode: a row of cards that glides sideways, the chosen one
## large in the middle with its neighbours small and dim either side.
##
## hud.gd calls show_menu(menu, pick, variant) with the picker's values:
## menu is "WHO:TITLE|colour|blurb/TITLE|colour|blurb;WHO:...", pick the
## character and variant which of their episodes. Each card shows the episode's
## thumbnail (res://thumbs/<title in lower case with _>.png, made by
## tools/media/thumbs.py), its title and a bar in its colour.

const CARD := Vector2(264, 356)       # a card, as drawn (art/card.png is 606 x 816)
const STEP := 236.0                   # from one card's middle to the next
const BIG := 1.14                     # the chosen card's size; the others are SMALL
const SMALL := 0.78
const GLIDE := 0.38                   # seconds a move takes
const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const ART := 606.0                    # card.png's width; SCREEN and PLATE are measured on it
const SCREEN := Rect2(50, 156, 504, 402)
const PLATE := Rect2(66, 594, 476, 152)

var _menu := ""
var _cards: Array[Control] = []
var _info: Array[Dictionary] = []     # per card: who, title, color, blurb
var _at := -1
var _move: Tween
var _time := 0.0

@onready var _strip: Control = $Strip
@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")
@onready var _frame: Texture2D = load("res://art/card.png")


func show_menu(menu: String, pick: int, variant: int) -> void:
	if menu != _menu:
		_build(menu)
	var index := 0
	for n in range(_info.size()):
		if _info[n]["pick"] == pick and _info[n]["variant"] == variant:
			index = n
	if index != _at:
		_go(index, _at < 0)


func _process(delta: float) -> void:
	_time += delta
	if _at >= 0 and _at < _cards.size():          # the chosen card breathes a little
		_cards[_at].get_node("Bar").modulate.a = 0.75 + 0.25 * sin(_time * 5.0)


func _build(menu: String) -> void:
	_menu = menu
	for card in _cards:
		card.queue_free()
	_cards.clear()
	_info.clear()
	_at = -1
	var rows := menu.split(";", false)
	for pick in range(rows.size()):
		var parts := rows[pick].split(":")
		if parts.size() < 2:
			continue
		var episodes := parts[1].split("/")
		for variant in range(episodes.size()):
			var bits := episodes[variant].split("|")
			var info := {"who": parts[0], "title": bits[0], "pick": pick, "variant": variant,
				"color": Color.html(bits[1]) if bits.size() > 1 else CREAM,
				"blurb": bits[2] if bits.size() > 2 else ""}
			_info.append(info)
			_cards.append(_card(info, _cards.size()))


func _card(info: Dictionary, n: int) -> Control:
	var card := Control.new()
	card.size = CARD
	card.pivot_offset = CARD / 2.0
	card.position = Vector2(n * STEP, 0)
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
	var path := "res://thumbs/%s.png" % str(info["title"]).to_lower().replace(" ", "_")
	if ResourceLoader.exists(path):
		shot.texture = load(path)
	shot.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shot.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	shot.clip_contents = true
	shot.position = screen.position
	shot.size = screen.size
	card.add_child(shot)
	var frame := TextureRect.new()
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
	card.scale = Vector2.ONE * SMALL
	card.modulate = Color(0.5, 0.5, 0.58, 1.0)
	_strip.add_child(card)
	return card


## Glide to card `index`: the row slides, the chosen card grows and the rest shrink and dim.
func _go(index: int, at_once: bool) -> void:
	_at = index
	var info := _info[index]
	var where := _strip.size.x / 2.0 - CARD.x / 2.0 - index * STEP
	if _move:
		_move.kill()
	var seconds := 0.0 if at_once else GLIDE
	_move = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_move.tween_property(_strip, "position:x", where, seconds)
	_move.tween_property($Back, "position:x", -60.0 - index * 14.0, seconds)        # the backdrop drifts behind
	for n in range(_cards.size()):
		var chosen := n == index
		var far: float = absf(n - index)
		_move.tween_property(_cards[n], "scale", Vector2.ONE * (BIG if chosen else SMALL), seconds)
		_move.tween_property(_cards[n], "position:y", 0.0 if chosen else 22.0, seconds)
		var light := 1.0 if chosen else clampf(0.72 - 0.17 * far, 0.3, 0.6)      # solid, but darker the further away
		_move.tween_property(_cards[n], "modulate", Color(light, light, light * 1.15, 1.0), seconds)
		_cards[n].z_index = 10 if chosen else 0
	$Who.text = info["who"]
	$Who.add_theme_color_override("font_color", info["color"])
	$Blurb.text = info["blurb"]
	$Count.text = "%d OF %d" % [index + 1, _info.size()]
	if not at_once:                                   # the name and the blurb blink in with the move
		$Who.modulate.a = 0.0
		$Blurb.modulate.a = 0.0
		var words := create_tween().set_parallel(true)
		words.tween_property($Who, "modulate:a", 1.0, GLIDE)
		words.tween_property($Blurb, "modulate:a", 1.0, GLIDE)
