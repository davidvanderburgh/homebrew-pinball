extends VideoStreamPlayer
## The television on the display. Give it clip names, best first, and it plays
## the first one that exists under res://clips, looping. With none it stays dark.

var _playing := ""
var _held := 0.0          # until when (seconds on the clock) an interruption keeps the picture; 0 for none, -1 for until let go


func _ready() -> void:
	finished.connect(play)   # belt and braces for the loop


## Put these clips on over whatever is showing, for `seconds` (or until release(), with seconds < 0).
## show_clip is ignored meanwhile, and what it last asked for comes back afterwards.
func interrupt(names: Array, seconds: float) -> void:
	_held = 0.0
	show_clip(names)
	_held = -1.0 if seconds < 0.0 else Time.get_ticks_msec() / 1000.0 + seconds


func release() -> void:
	_held = 0.0


func show_clip(names: Array) -> void:
	if _held < 0.0 or (_held > 0.0 and Time.get_ticks_msec() / 1000.0 < _held):
		return
	_held = 0.0
	for clip in names:
		var path := "res://clips/%s.ogv" % clip
		if not FileAccess.file_exists(path):
			continue
		if path != _playing:
			_playing = path
			var video := VideoStreamTheora.new()
			video.file = path
			stream = video
			play()
			_flash()
		return
	if _playing != "":
		_playing = ""
		stop()
		stream = null


## A quick white flash over the picture, like changing channel.
func _flash() -> void:
	var flash := get_node_or_null("../Flash") as ColorRect
	if flash == null:
		return
	flash.color.a = 0.85
	create_tween().tween_property(flash, "color:a", 0.0, 0.45)
