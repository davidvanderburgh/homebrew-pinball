extends Control
## The high score boards, in attract: they take the television in turn with
## the show's opening. attract.gd calls tick(delta, records) every frame with
## the machine value pincore_records (JSON, core/pincore/records.py).
## First the grand champions, then the champion of each episode, six to a page,
## then the TROPHY ROOM (core/pincore/players.py): the saved players ranked by
## trophies, and a wall of trophies for each of the top three, won ones lit.
## Before them all: who made it, how to play, the episodes, the multiballs and
## what is worth knowing, read from the game's own settings (the machine value
## pincore_guide, core/pincore/guide.py). The flippers step through the screens,
## either way; left alone they turn by themselves, and each change of picture
## is a television changing channel: static, then the new picture coming on.

const CREAM := Color(1.0, 0.97, 0.84)
const YELLOW := Color(1.0, 0.86, 0.3)
const TEAL := Color(0.45, 0.9, 0.92)
const CLIP := 9.0          # seconds of the opening between boards
const PAGE := 7.0          # seconds a page is up
const LOGO := "res://art/bad_logo.png"
const LOGO_LIT := "res://art/bad_logo_a.png"       # the same picture with only its loose letter alight
const LOGO_OFF := "res://art/bad_logo_a_off.png"   # and with it dark
const LOGO_HANG := Vector2(416.0, 209.0)           # the one nail it swings from, inside the letter
const LOGO_SPARK := Vector2(412.0, 190.0)          # where in that picture the sparks come from (make_logo_neon.py prints the letter's place)
const SPLIT := {"The episodes": [0.24, 23], "The multiballs": [0.44, 21], "Worth knowing": [0.4, 21]}      # a two-column page's left share and type size
const PER_PAGE := 6
const ROW := 62.0

var _json := ""
var _pages: Array = []     # each: [title, [[left, middle, right], ...]]
var _at := -1              # the page showing; -1 while the opening plays
var _left := CLIP
var _time := 0.0
var _step := 0             # the flippers' count when last looked
var _stepped := false      # it has been looked at once
var _cup: Texture2D = preload("res://art/trophy.png")
var _guide := ""
var _busy: Tween = null

@onready var _font: Font = load("res://fonts/Righteous-Regular.ttf")
@onready var _back: Control = $Back
@onready var _title: Label = $Title
@onready var _rows: Control = $Rows
var _page: Control              # everything a page is made of: this is what folds away and opens
var _static: ColorRect          # television static, behind the page: what the set shows between pictures
var _beam: ColorRect            # the white-hot line a picture is while it is folded
var _showing := ""              # which part of attract is up: brand, guide, scores, trophies

const STATIC := """
shader_type canvas_item;
// Snow: a fresh grid of grey specks twenty-four times a second, with faint scan lines and a slow roll.
void fragment() {
	vec2 cell = floor(UV * vec2(212.0, 160.0));
	float tick = floor(TIME * 24.0);
	float speck = fract(sin(dot(cell + tick * 7.13, vec2(12.9898, 78.233))) * 43758.5453);
	float lines = 0.86 + 0.14 * sin(UV.y * 500.0);
	float roll = 0.9 + 0.1 * sin(UV.y * 6.0 - TIME * 5.0);
	COLOR = vec4(vec3(0.08 + 0.62 * speck * lines * roll), 1.0);
}
"""


## The scene has the picture's parts straight under this node. They go into one page, so a page can fold away
## and open without leaving the television's glass: this node clips, and never moves itself.
func _ready() -> void:
	clip_contents = true
	_static = ColorRect.new()
	_static.size = size
	var snow := ShaderMaterial.new()
	snow.shader = Shader.new()
	snow.shader.code = STATIC
	_static.material = snow
	add_child(_static)
	move_child(_static, 0)
	_page = Control.new()
	_page.size = size
	_page.pivot_offset = size / 2.0
	_page.clip_contents = true
	add_child(_page)
	for part in [$Back, $Dim, $Title, $Rows]:
		remove_child(part)
		_page.add_child(part)
	_beam = ColorRect.new()
	_beam.size = size
	_beam.pivot_offset = size / 2.0
	_beam.color = Color(1, 1, 1, 0)
	_beam.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_beam)


func tick(delta: float, records: String, players: String = "", trophies: String = "", step: int = 0, guide: String = "") -> void:
	_time += delta
	_back.position.x = -150.0 + 60.0 * sin(_time * 0.25)
	if records + players + trophies + guide != _json:
		_json = records + players + trophies + guide
		_guide = guide
		_read(records)
		_read_players(players, trophies)
	if step != _step:                                 # a flipper: that many screens on, or back
		if _stepped:
			_turn(step - _step)
		_step = step
		_stepped = true
		return
	_left -= delta
	if _left > 0.0:
		return
	if _pages.is_empty() or _at + 1 >= _pages.size():
		_at = -1
		_left = CLIP
		_off()
	else:
		_at += 1
		_left = PAGE
		_show(_pages[_at])


## Move `by` screens: the opening counts as one, between the last page and the first.
func _turn(by: int) -> void:
	var screens := _pages.size() + 1
	_at = posmod(_at + 1 + by, screens) - 1
	if _at < 0:
		_left = CLIP
		_off()
	else:
		_left = PAGE * 2.5                             # chosen by hand: it stays a while
		_show(_pages[_at])


func _read(records: String) -> void:
	_pages.clear()
	if ResourceLoader.exists(LOGO):
		_pages.append(["", "logo"])
	_pages.append(["How to play", [
		["START", "", "PLAY A GAME"],
		["LEFT FLIPPER + START", "", "PLAY AS A SAVED PLAYER"],
		["BOTH FLIPPERS + START", "", "CO-OP: SHARE ONE SEASON"],
		["HOLD BOTH FLIPPERS", "", "CHALLENGE: ONE MODE, ONE BALL"],
		["A FLIPPER", "", "THE NEXT SCREEN"]]])
	var guide = JSON.parse_string(_guide)
	if typeof(guide) == TYPE_DICTIONARY:
		var rows := []
		for entry in guide.get("episodes", []):
			rows.append([str(entry[0]), "", "  /  ".join(PackedStringArray(entry[1]))])
		if not rows.is_empty():
			_pages.append(["The episodes", rows])
		rows = []
		for entry in guide.get("wizards", []):
			rows.append([str(entry[0]), "", str(entry[1])])
		if not rows.is_empty():
			_pages.append(["The multiballs", rows])
		rows = []
		for entry in guide.get("worth", []):
			rows.append([str(entry[0]), "", str(entry[1])])
		if not rows.is_empty():
			_pages.append(["Worth knowing", rows])
	var data = JSON.parse_string(records)
	if typeof(data) != TYPE_DICTIONARY:
		return
	var grand: Array = data.get("grand", [])
	if not grand.is_empty():
		var rows := []    # (its own name: the pages below are built in _champions)
		for n in range(grand.size()):
			rows.append(["%d" % (n + 1), str(grand[n][0]), _commas(int(grand[n][1]))])
		_pages.append(["Grand champions", rows])
	_champions("Episode champions", data.get("modes", {}))
	_champions("Challenge champions", data.get("challenge", {}))


## The trophy room: everyone ranked, then a wall for each of the top three.
func _read_players(players: String, trophies: String) -> void:
	var data = JSON.parse_string(players)
	if typeof(data) != TYPE_DICTIONARY or trophies == "":
		return
	var all: Array = data.get("players", [])
	if all.is_empty():
		return
	all.sort_custom(func(a, b): return a["trophies"].size() > b["trophies"].size())
	var list := trophies.split(";", false)
	var rows := []
	for n in range(mini(all.size(), PER_PAGE)):
		rows.append(["%d" % (n + 1), str(all[n]["name"]), "%d OF %d TROPHIES" % [all[n]["trophies"].size(), list.size()]])
	_pages.append(["Trophy room", rows])
	for n in range(mini(all.size(), 3)):
		_pages.append(["%s: %d of %d" % [all[n]["name"], all[n]["trophies"].size(), list.size()], list, all[n]["trophies"]])


## A wall of every trophy, four across: the ones this player has won are lit.
func _wall(page: Array) -> void:
	_title.text = page[0]
	for row in _rows.get_children():
		row.queue_free()
	var list: PackedStringArray = page[1]
	var won: Array = page[2]
	var wide: float = _rows.size.x / 4.0
	var tall: float = minf(66.0, _rows.size.y / ceilf(list.size() / 4.0))
	for n in range(list.size()):
		var bits := list[n].split("|")
		var has: bool = won.has(bits[0])
		var cell := Control.new()
		cell.size = Vector2(wide, tall)
		cell.position = Vector2((n % 4) * wide, (n / 4) * tall + 30.0)
		cell.modulate = Color(1, 1, 1, 0)
		var cup := TextureRect.new()
		cup.texture = _cup
		cup.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		cup.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		cup.size = Vector2(40, tall - 8)
		cup.modulate = Color(1, 1, 1) if has else Color(0.16, 0.2, 0.42)
		cell.add_child(cup)
		var label := Label.new()
		label.text = bits[1] if bits.size() > 1 else bits[0]
		label.add_theme_font_override("font", _font)
		label.add_theme_font_size_override("font_size", 15)
		label.add_theme_color_override("font_color", YELLOW if has else Color(0.4, 0.48, 0.7))
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.autowrap_mode = TextServer.AUTOWRAP_WORD
		label.position = Vector2(46, 0)
		label.size = Vector2(wide - 50, tall - 8)
		cell.add_child(label)
		_rows.add_child(cell)
		var arrive := create_tween().set_parallel(true)
		arrive.tween_property(cell, "position:y", cell.position.y - 30.0, 0.3).set_delay(0.025 * n).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		arrive.tween_property(cell, "modulate:a", 1.0, 0.2).set_delay(0.025 * n)


## Pages of the best of each board in `modes`, six to a page.
func _champions(title: String, modes: Dictionary) -> void:
	var rows := []
	for mode in modes:
		var top: Array = modes[mode].get("top", [])
		if top.is_empty():
			continue
		rows.append([str(modes[mode].get("title", mode)), str(top[0][0]), _commas(int(top[0][1]))])
		if rows.size() == PER_PAGE:
			_pages.append([title, rows])
			rows = []
	if not rows.is_empty():
		_pages.append([title, rows])


## Put a page up. Between the parts of attract (the makers, the guide, the scores, the trophies) the television
## changes picture: what is showing shrinks to a bright line and a dot with static behind it, and the new page
## comes on like a tube warming up, a dot, a line across the middle, then the whole screen. It is over in under
## half a second. Between two pages of the same part there is no static: the new page is simply there. (The same picture-coming-on as the game cards in PAD's app.)
const LINE := Vector2(1.0, 0.008)       # a picture folded to a line
const DOT := Vector2(0.04, 0.008)       # and to a dot

func _show(page: Array) -> void:
	if _busy and _busy.is_valid():
		_busy.kill()
	var area := _area(page)
	var same: bool = visible and area == _showing
	_showing = area
	_busy = create_tween()
	if same:                                                # the next page of the same thing: no static, just a blink
		_fold(Vector2.ONE, 0.0)
		_build(page)
		_beam.color.a = 0.28
		_busy.tween_property(_beam, "color:a", 0.0, 0.16)
		return
	if not visible:                                         # over the show's opening: the set cuts to static first
		visible = true
		modulate.a = 1.0
		_fold(DOT, 1.0)
		_busy.tween_interval(0.05)
	else:
		_busy.tween_method(_fold_to.bind(_page.scale, LINE), 0.0, 1.0, 0.07).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
		_busy.tween_method(_fold_to.bind(LINE, DOT), 0.0, 1.0, 0.05)
		_busy.tween_interval(0.05)                          # a blink of static
	_busy.tween_callback(_build.bind(page))
	_busy.tween_method(_fold_to.bind(DOT, LINE), 0.0, 1.0, 0.09).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_busy.tween_method(_fold_to.bind(LINE, Vector2.ONE), 0.0, 1.0, 0.22).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


## Which part of attract a page belongs to. Static only comes up between parts, never between two pages of one.
func _area(page: Array) -> String:
	if page.size() == 2 and typeof(page[1]) == TYPE_STRING:
		return "brand"
	var title := str(page[0])
	if title in ["How to play", "The episodes", "The multiballs", "Worth knowing"]:
		return "guide"
	if title.ends_with("champions"):
		return "scores"
	return "trophies"


## The picture at one size: the page and, over it, the white beam it is while it is small.
func _fold(to: Vector2, glare: float) -> void:
	_page.scale = to
	_beam.scale = to
	_beam.color.a = glare


func _fold_to(t: float, from: Vector2, to: Vector2) -> void:
	var now := from.lerp(to, t)
	_fold(now, clampf(1.0 - (now.y - 0.008) / 0.5, 0.0, 1.0))        # white hot as a line, clear once it is half open


## Back to the show's opening: the page folds to a dot, static for a moment, and the set clears.
func _off() -> void:
	if not visible:
		return
	if _busy and _busy.is_valid():
		_busy.kill()
	_busy = create_tween()
	_showing = ""
	_busy.tween_method(_fold_to.bind(_page.scale, LINE), 0.0, 1.0, 0.07).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	_busy.tween_method(_fold_to.bind(LINE, DOT), 0.0, 1.0, 0.05)
	_busy.tween_callback(func() -> void: _fold(Vector2.ZERO, 0.0))
	_busy.tween_interval(0.05)
	_busy.tween_property(self, "modulate:a", 0.0, 0.1)
	_busy.tween_callback(hide)


## Who made it: the logo arriving over a turning burst, and the names under it.
func _logo() -> void:
	_title.text = ""
	for row in _rows.get_children():
		row.queue_free()
	var wide: float = _rows.size.x
	var burst := TextureRect.new()
	burst.texture = load("res://art/burst.png")
	burst.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	burst.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	burst.size = Vector2(520, 520)
	burst.position = Vector2(wide / 2.0 - 260.0, -120.0)
	burst.pivot_offset = burst.size / 2.0
	burst.modulate = Color(1.0, 0.25, 0.5, 0.12)
	_rows.add_child(burst)
	burst.create_tween().set_loops().tween_property(burst, "rotation", TAU, 24.0).from(0.0)      # its own tween: it ends with the burst
	var logo := TextureRect.new()
	logo.texture = load(LOGO)
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	logo.size = Vector2(wide, 420.0)
	logo.position = Vector2(0.0, -108.0)
	logo.pivot_offset = logo.size / 2.0
	logo.scale = Vector2.ONE * 0.5
	logo.modulate.a = 0.0
	_rows.add_child(logo)
	if ResourceLoader.exists(LOGO_LIT):                   # the sign's loose letter: it stutters, goes out and comes back
		var picture: Vector2 = logo.texture.get_size()
		var fit: float = minf(logo.size.x / picture.x, logo.size.y / picture.y)
		var hang := Control.new()                             # the letter, dark and lit, hung from its one good fixing
		hang.size = logo.size
		hang.pivot_offset = (logo.size - picture * fit) / 2.0 + LOGO_HANG * fit
		logo.add_child(hang)
		var lit: TextureRect = null
		for file in [LOGO_OFF, LOGO_LIT]:
			lit = TextureRect.new()
			lit.texture = load(file)
			lit.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			lit.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			lit.size = logo.size
			hang.add_child(lit)
		# sparks from the loose letter, thrown each time it goes out or comes back
		var sparks := CPUParticles2D.new()
		sparks.position = (logo.size - picture * fit) / 2.0 + LOGO_SPARK * fit
		sparks.emitting = false
		sparks.one_shot = true
		sparks.explosiveness = 0.95
		sparks.amount = 26
		sparks.lifetime = 0.7
		sparks.direction = Vector2(0, -1)
		sparks.spread = 80.0
		sparks.initial_velocity_min = 90.0
		sparks.initial_velocity_max = 380.0
		sparks.gravity = Vector2(0, 780)
		sparks.scale_amount_min = 3.0
		sparks.scale_amount_max = 7.0
		sparks.emission_shape = CPUParticles2D.EMISSION_SHAPE_SPHERE
		sparks.emission_sphere_radius = 34.0 * fit
		var fade := Gradient.new()
		fade.set_color(0, Color(1.0, 0.98, 0.85, 1.0))        # white hot, then gold, then gone
		fade.add_point(0.4, Color(1.0, 0.78, 0.3, 1.0))
		fade.set_color(2, Color(1.0, 0.35, 0.3, 0.0))
		sparks.color_ramp = fade
		logo.add_child(sparks)
		var flicker := lit.create_tween().set_loops()
		var was := 1.0
		var push := -0.07                                     # radians: each jolt shoves it the other way, a little
		for step in [[1.0, 1.5], [0.0, 0.07], [1.0, 0.09], [0.0, 0.06], [0.45, 0.06], [1.0, 0.9], [0.0, 0.52], [0.45, 0.07],
				[0.0, 0.11], [1.0, 0.08], [0.0, 0.09], [1.0, 2.1], [0.45, 0.06], [0.0, 0.85], [1.0, 0.06], [0.0, 0.06]]:
			flicker.tween_property(lit, "modulate:a", float(step[0]), 0.015)
			if (float(step[0]) > 0.5) != (was > 0.5):
				flicker.tween_callback(sparks.restart)
				push = -push
				flicker.tween_callback(_swing.bind(hang, push))
			was = float(step[0])
			flicker.tween_interval(float(step[1]))
	var come := create_tween().set_parallel(true)
	come.tween_property(logo, "scale", Vector2.ONE, 0.9).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	come.tween_property(logo, "modulate:a", 1.0, 0.25)
	var lines := [["PRESENTS", TEAL, 26, 322.0], ["THE JETSONS", YELLOW, 42, 356.0], ["A GAME BY BEN AND DAVID", CREAM, 20, 416.0]]
	for n in range(lines.size()):
		var row := Control.new()
		row.size = Vector2(wide, 60.0)
		row.position = Vector2(0.0, float(lines[n][3]) + 30.0)
		row.modulate.a = 0.0
		var label := Label.new()
		label.text = lines[n][0]
		label.add_theme_font_override("font", _font)
		label.add_theme_font_size_override("font_size", lines[n][2])
		label.add_theme_color_override("font_color", lines[n][1])
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.size = Vector2(wide, 60.0)
		row.add_child(label)
		_rows.add_child(row)
		var up := create_tween().set_parallel(true)
		up.tween_property(row, "position:y", float(lines[n][3]), 0.4).set_delay(0.5 + 0.18 * n).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		up.tween_property(row, "modulate:a", 1.0, 0.25).set_delay(0.5 + 0.18 * n)


## The loose letter is jolted: it swings out, back past the middle, and settles.
func _swing(hang: Control, push: float) -> void:
	if hang.has_meta("swing"):
		var old: Tween = hang.get_meta("swing")
		if old and old.is_valid():
			old.kill()
	var swing := hang.create_tween().set_trans(Tween.TRANS_SINE)
	swing.tween_property(hang, "rotation", push, 0.11).set_ease(Tween.EASE_OUT)
	swing.tween_property(hang, "rotation", -push * 0.6, 0.24).set_ease(Tween.EASE_IN_OUT)
	swing.tween_property(hang, "rotation", push * 0.32, 0.22).set_ease(Tween.EASE_IN_OUT)
	swing.tween_property(hang, "rotation", -push * 0.14, 0.2).set_ease(Tween.EASE_IN_OUT)
	swing.tween_property(hang, "rotation", 0.0, 0.2).set_ease(Tween.EASE_IN_OUT)
	hang.set_meta("swing", swing)


func _build(page: Array) -> void:
	if page.size() == 2 and typeof(page[1]) == TYPE_STRING:
		return _logo()
	if page.size() > 2:
		return _wall(page)
	_title.text = page[0]
	for row in _rows.get_children():
		row.queue_free()
	var rows: Array = page[1]
	var wide: float = _rows.size.x
	for n in range(rows.size()):
		var row := Control.new()
		row.size = Vector2(wide, ROW)
		row.position = Vector2(300.0, n * ROW)
		row.modulate.a = 0.0
		var grand: bool = str(rows[n][0]).length() <= 2
		var words: bool = not str(rows[n][2]).left(1).is_valid_int() or str(rows[n][2]).contains(" ")     # not a score
		if str(rows[n][1]) == "":                     # two columns: what to press, and what it does
			var split: Array = SPLIT.get(str(page[0]), [0.42, 26])
			_text(row, str(rows[n][0]), 0.0, wide * float(split[0]), YELLOW, HORIZONTAL_ALIGNMENT_LEFT, int(split[1]))
			_text(row, str(rows[n][2]), wide * float(split[0]), wide * (1.0 - float(split[0])), CREAM, HORIZONTAL_ALIGNMENT_RIGHT, int(split[1]))
			_rows.add_child(row)
			var come := create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			come.tween_property(row, "position:x", 0.0, 0.35).set_delay(0.09 * n)
			come.tween_property(row, "modulate:a", 1.0, 0.2).set_delay(0.09 * n)
			continue
		_text(row, str(rows[n][0]), 0.0, wide * (0.1 if grand else 0.5), TEAL if grand else CREAM, HORIZONTAL_ALIGNMENT_LEFT, 40 if grand else 28)
		_text(row, str(rows[n][1]), wide * (0.14 if grand else 0.5), wide * 0.16, YELLOW, HORIZONTAL_ALIGNMENT_LEFT, 40 if grand else 30)
		_text(row, str(rows[n][2]), wide * 0.4, wide * 0.6, CREAM, HORIZONTAL_ALIGNMENT_RIGHT, 30 if words or not grand else 40)
		_rows.add_child(row)
		var slide := create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		slide.tween_property(row, "position:x", 0.0, 0.35).set_delay(0.09 * n)        # one after the other
		slide.tween_property(row, "modulate:a", 1.0, 0.2).set_delay(0.09 * n)


func _text(row: Control, text: String, x: float, wide: float, color: Color, align: int, size: int) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_font_override("font", _font)
	while size > 13 and _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > wide - 6.0:
		size -= 1                                     # a long line is set smaller, never cut off
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.horizontal_alignment = align
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.clip_text = true
	label.position = Vector2(x, 0)
	label.size = Vector2(wide, ROW)
	row.add_child(label)


func _commas(n: int) -> String:
	var digits := str(abs(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return digits + out