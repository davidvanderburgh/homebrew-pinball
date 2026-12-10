extends Node
## Where the display's window was: put back there the next time it opens.
##
## Only for a window on a desk (the dev view). On the machine the display fills its screen and this does
## nothing, and it does nothing for a scripted run (tools/shots.py), whose window is hidden on purpose.
## The place is kept on this PC, in the display's own data folder.

const FILE := "user://window_place.cfg"

var _was := Rect2i()
var _since := 0.0


func _ready() -> void:
	if OS.get_environment("PINBALL_SCRIPT") != "" or DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_WINDOWED:
		set_process(false)
		return
	var kept := ConfigFile.new()
	if kept.load(FILE) == OK:
		var at: Vector2i = kept.get_value("window", "position", Vector2i.ZERO)
		var size: Vector2i = kept.get_value("window", "size", Vector2i.ZERO)
		if size.x >= 320 and size.y >= 200 and _on_a_screen(Rect2i(at, size)):
			DisplayServer.window_set_size(size)
			DisplayServer.window_set_position(at)
	_was = _now()


func _now() -> Rect2i:
	return Rect2i(DisplayServer.window_get_position(), DisplayServer.window_get_size())


## Is enough of this window on a screen that is plugged in now to be found and dragged?
func _on_a_screen(window: Rect2i) -> bool:
	var grip := Rect2i(window.position + Vector2i(40, 0), Vector2i(maxi(1, window.size.x - 80), 40))       # its title bar
	for n in range(DisplayServer.get_screen_count()):
		if Rect2i(DisplayServer.screen_get_position(n), DisplayServer.screen_get_size(n)).intersects(grip):
			return true
	return false


func _process(delta: float) -> void:
	_since += delta
	if _since < 1.0:
		return
	_since = 0.0
	if DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_WINDOWED:       # minimised or maximised: not a place to keep
		return
	var now := _now()
	if now == _was:
		return
	_was = now
	var kept := ConfigFile.new()
	kept.set_value("window", "position", now.position)
	kept.set_value("window", "size", now.size)
	kept.save(FILE)
