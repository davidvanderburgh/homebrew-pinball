extends Control
## The original game's picture and sound, as core/pincore/stock_host.py sends them.
##
## Every message either way is one letter, a 4-byte length and that many bytes:
##   in:   C  where the picture goes (JSON)    F  a frame: width, height, RGB    A  sound, 16-bit stereo
##         P  a frame as a PNG file (shown smooth)    S  a sound file to play now (JSON: path, volume)
##         H  a button is held to leave this game (JSON: ms until it does, 0 when it was let go)
##   out:  K  a key went down or up (JSON)     N  how many frames of sound there is room for
##         Q  back to the new game (F10)
##
## For checks: `-- --shot=<png> --shot-after=<seconds>` saves what is on screen and closes.

const RATE := 44100
## The original game's picture is a dot display's: each pixel of a frame is drawn as a round dot.
const DOTS := """
shader_type canvas_item;
uniform vec2 dots = vec2(128.0, 64.0);
void fragment() {
	vec2 at = UV * dots;
	vec3 lit = texture(TEXTURE, (floor(at) + 0.5) / dots).rgb;
	float edge = fwidth(at.x) * 0.75;
	float round = 1.0 - smoothstep(0.43 - edge, 0.43 + edge, length(fract(at) - 0.5));
	COLOR = vec4(lit * round, 1.0);
}
"""
const ASK := 1024            # ask for sound once there is room for this many frames

var port := 5061
var tcp: StreamPeerTCP
var linked := false
var inbox := PackedByteArray()
var retry := 0.0
var picture: TextureRect
var texture: ImageTexture
var playback: AudioStreamGeneratorPlayback
var asked := false
var shot := ""
var shot_after := 0.0
var shown := 0.0             # seconds since the first frame
var dots: ShaderMaterial
var hold_ms := 0.0           # a held button leaves this game after this long (0: nothing is held)
var held := 0.0              # seconds of that gone
var over: Control            # drawn on top of the picture


func _ready() -> void:
	if OS.has_environment("PINBALL_STOCK_PORT"):
		port = int(OS.get_environment("PINBALL_STOCK_PORT"))
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--shot="):
			shot = arg.trim_prefix("--shot=")
		elif arg.begins_with("--shot-after="):
			shot_after = float(arg.trim_prefix("--shot-after="))
	picture = TextureRect.new()
	picture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST      # the dots stay dots
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_SCALE
	picture.position = Vector2(0, 60)
	picture.size = Vector2(1920, 960)
	add_child(picture)
	over = Control.new()
	over.mouse_filter = Control.MOUSE_FILTER_IGNORE
	over.draw.connect(_over)
	add_child(over)
	var stream := AudioStreamGenerator.new()
	stream.mix_rate = RATE
	stream.buffer_length = 0.1
	var player := AudioStreamPlayer.new()
	player.stream = stream
	add_child(player)
	player.play()
	playback = player.get_stream_playback()
	if DisplayServer.window_get_mode() in [DisplayServer.WINDOW_MODE_FULLSCREEN, DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN]:
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN


func _process(delta: float) -> void:
	if hold_ms > 0.0:
		held += delta
		over.queue_redraw()
	if texture != null:
		shown += delta
		if shot != "" and shown >= shot_after:
			get_viewport().get_texture().get_image().save_png(shot)
			get_tree().quit()
			return
	if tcp == null or tcp.get_status() in [StreamPeerTCP.STATUS_NONE, StreamPeerTCP.STATUS_ERROR]:
		linked = false
		retry -= delta
		if retry <= 0.0:            # the game is not up yet, or has gone: keep trying
			retry = 0.5
			tcp = StreamPeerTCP.new()
			tcp.connect_to_host("127.0.0.1", port)
			inbox = PackedByteArray()
			asked = false
		return
	tcp.poll()
	if tcp.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		return
	if not linked:
		linked = true
		tcp.set_no_delay(true)
	var waiting := tcp.get_available_bytes()
	if waiting > 0:
		var got := tcp.get_data(waiting)
		if got[0] == OK:
			inbox.append_array(got[1])
	var at := 0
	while inbox.size() - at >= 5:
		var length := inbox.decode_u32(at + 1)
		if inbox.size() - at < 5 + length:
			break
		_heard(inbox[at], inbox.slice(at + 5, at + 5 + length))
		at += 5 + length
	if at > 0:
		inbox = inbox.slice(at)
	if not asked and playback.get_frames_available() >= ASK:
		asked = true
		var count := PackedByteArray()
		count.resize(4)
		count.encode_u32(0, playback.get_frames_available())
		_send("N", count)


func _heard(kind: int, body: PackedByteArray) -> void:
	match char(kind):
		"F":
			var image := Image.create_from_data(body.decode_u16(0), body.decode_u16(2), false, Image.FORMAT_RGB8, body.slice(4))
			if dots == null:
				dots = ShaderMaterial.new()
				dots.shader = Shader.new()
				dots.shader.code = DOTS
			dots.set_shader_parameter("dots", Vector2(image.get_size()))
			picture.material = dots
			picture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			if texture == null or texture.get_size() != Vector2(image.get_size()):
				texture = ImageTexture.create_from_image(image)
				picture.texture = texture
			else:
				texture.update(image)
		"P":
			var png := Image.new()
			if png.load_png_from_buffer(body) == OK:
				picture.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
				picture.material = null
				texture = ImageTexture.create_from_image(png)
				picture.texture = texture
		"H":
			var what = JSON.parse_string(body.get_string_from_utf8())
			hold_ms = float(what.get("ms", 0)) if what is Dictionary else 0.0
			held = 0.0
			over.queue_redraw()
		"S":
			var what = JSON.parse_string(body.get_string_from_utf8())
			if what is Dictionary:
				_play(str(what.get("path", "")), float(what.get("volume", 1.0)))
		"A":
			asked = false
			var count := body.size() / 4
			var frames := PackedVector2Array()
			frames.resize(count)
			for i in count:
				frames[i] = Vector2(body.decode_s16(i * 4) / 32768.0, body.decode_s16(i * 4 + 2) / 32768.0)
			playback.push_buffer(frames)
		"C":
			var where = JSON.parse_string(body.get_string_from_utf8())
			if where is Dictionary:
				picture.position = Vector2(where.get("x", 0), where.get("y", 60))
				picture.size = Vector2(where.get("w", 1920), where.get("h", 960))


func _over() -> void:
	# a button is held to leave this game: a panel over the picture, and a bar that fills until it does
	if hold_ms <= 0.0:
		return
	var font := ThemeDB.fallback_font
	var navy := Color(0.04, 0.08, 0.22)
	var panel := Rect2(picture.position + Vector2(picture.size.x / 2.0 - 600.0, picture.size.y - 350.0), Vector2(1200, 290))
	_box(panel, Color(navy, 0.94), 40, Color(1.0, 0.97, 0.84), 6)
	over.draw_string(font, panel.position + Vector2(0, 90), "SWITCH GAMES", HORIZONTAL_ALIGNMENT_CENTER, 1200, 64, Color(1.0, 0.86, 0.3))
	over.draw_string(font, panel.position + Vector2(0, 150), "KEEP HOLDING  -  LET GO TO STAY", HORIZONTAL_ALIGNMENT_CENTER, 1200, 36, Color(0.45, 0.9, 0.92))
	var bar := Rect2(panel.position + Vector2(100, 190), Vector2(1000, 48))
	_box(bar, Color(0.07, 0.14, 0.36), 24, Color(0.16, 0.25, 0.53), 3)
	var share := clampf(held * 1000.0 / hold_ms, 0.0, 1.0)
	if share > 0.0:
		_box(Rect2(bar.position, Vector2(maxf(48.0, bar.size.x * share), bar.size.y)), Color(1.0, 0.58, 0.2), 24)


func _box(rect: Rect2, color: Color, round: int, border := Color(0, 0, 0, 0), thick := 0) -> void:
	var box := StyleBoxFlat.new()
	box.bg_color = color
	box.set_corner_radius_all(round)
	if thick > 0:
		box.border_color = border
		box.set_border_width_all(thick)
	over.draw_style_box(box, rect)


func _play(path: String, volume: float) -> void:
	var sound: AudioStream = null
	if path.to_lower().ends_with(".ogg"):
		sound = AudioStreamOggVorbis.load_from_file(path)
	elif path.to_lower().ends_with(".wav"):
		sound = AudioStreamWAV.load_from_file(path)
	if sound == null:
		return
	var player := AudioStreamPlayer.new()
	player.stream = sound
	player.volume_db = linear_to_db(clampf(volume, 0.001, 1.0))
	player.finished.connect(player.queue_free)
	add_child(player)
	player.play()


func _send(kind: String, body: PackedByteArray) -> void:
	if not linked:
		return
	var head := PackedByteArray()
	head.resize(5)
	head.encode_u8(0, kind.unicode_at(0))
	head.encode_u32(1, body.size())
	tcp.put_data(head + body)


func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or event.echo:
		return
	if event.keycode == KEY_F10:
		if event.pressed:
			_send("Q", PackedByteArray())
		return
	var key := OS.get_keycode_string(event.keycode).to_upper().replace(" ", "")
	_send("K", JSON.stringify({"key": key, "down": event.pressed}).to_utf8_buffer())
