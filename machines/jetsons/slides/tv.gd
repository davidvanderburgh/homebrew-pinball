extends VideoStreamPlayer
## The television on the display. Give it clip names, best first, and it plays
## the first one that exists under res://clips, looping. With none it stays dark.

var _playing := ""


func _ready() -> void:
	finished.connect(play)   # belt and braces for the loop


func show_clip(names: Array) -> void:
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
		return
	if _playing != "":
		_playing = ""
		stop()
		stream = null
