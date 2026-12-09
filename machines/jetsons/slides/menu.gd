extends Control
## Choose your episode: a row of cards that glides sideways, the chosen one
## large in the middle with its neighbours small and dim either side.
##
## hud.gd calls show_menu(menu, pick, variant) with the picker's values:
## menu is "WHO:TITLE|colour|blurb/TITLE|colour|blurb;WHO:...", pick the
## character and variant which of their episodes. Each card shows the episode's
## thumbnail (res://thumbs/<title in lower case with _>.png, made by
## tools/media/thumbs.py), its title and a bar in its colour.

const CARD := Vector2(310, 356)       # a card, as drawn
const STEP := 300.0                   # from one card's middle to the next
const BIG := 1.14                     # the chosen card's size; the others are SMALL
const SMALL := 0.78
const GLIDE := 0.38                   # seconds a move takes
const NAVY := Color(0.05, 0.1, 0.27)
const CREAM := Color(1.0, 0.97, 0.84)
const BORDER := [35, 57, 35, 37]      # monitor.png: left, top, right, bottom
const CORNER := [100, 88, 100, 68]

var _menu := ""
var _cards: Array[Control] = []
var _info: Array[Dictionary] = []     # per card: who, title, color, blurb
var _at := -1
var _move: Tween
var _time := 0.0

@onready var _strip: Control = $Strip
@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")
@onready var _frame: Texture2D = load("res://art/monitor.png")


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
	var inner := Rect2(BORDER[0] - 3, BORDER[1] - 3, CARD.x - BORDER[0] - BORDER[2] + 6, CARD.y - BORDER[1] - BORDER[3] + 6)
	var glass := ColorRect.new()
	glass.color = Color(0.04, 0.08, 0.22)
	glass.position = inner.position
	glass.size = inner.size
	card.add_child(glass)
	# the thumbnail fills the top of the screen at 4:3
	var shot := TextureRect.new()
	var path := "res://thumbs/%s.png" % str(info["title"]).to_lower().replace(" ", "_")
	if ResourceLoader.exists(path):
		shot.texture = load(path)
	shot.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shot.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	shot.clip_contents = true
	shot.position = inner.position
	shot.size = Vector2(inner.size.x, inner.size.x * 0.75)
	card.add_child(shot)
	var bar := ColorRect.new()
	bar.name = "Bar"
	bar.color = info["color"]
	bar.position = Vector2(inner.position.x, shot.position.y + shot.size.y)
	bar.size = Vector2(inner.size.x, 8)
	card.add_child(bar)
	var title := Label.new()
	title.text = info["title"]
	title.add_theme_font_override("font", _font)
	title.add_theme_font_size_override("font_size", 22)
	title.add_theme_color_override("font_color", CREAM)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.position = Vector2(inner.position.x + 6, bar.position.y + 8)
	title.size = Vector2(inner.size.x - 12, inner.end.y - bar.position.y - 10)
	card.add_child(title)
	var frame := NinePatchRect.new()
	frame.texture = _frame
	frame.patch_margin_left = CORNER[0]
	frame.patch_margin_top = CORNER[1]
	frame.patch_margin_right = CORNER[2]
	frame.patch_margin_bottom = CORNER[3]
	frame.size = CARD
	card.add_child(frame)
	card.scale = Vector2.ONE * SMALL
	card.modulate = Color(1, 1, 1, 0.5)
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
		_move.tween_property(_cards[n], "modulate:a", 1.0 if chosen else clampf(0.7 - 0.2 * far, 0.15, 0.6), seconds)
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
