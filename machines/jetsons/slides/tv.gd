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
