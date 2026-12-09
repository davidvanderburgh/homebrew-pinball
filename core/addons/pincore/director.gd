extends Node
## Plays a script of switch presses on the running game and saves pictures
## of the display. For checks and for showing work.
##
## Does nothing unless the PINBALL_SCRIPT environment variable names a file
## (tools/shots.py sets it), so a played game never sees it. One step a line:
##
##   wait 2.5             let the game run for 2.5 seconds
##   hit s_ramp           press and release a switch
##   on s_scoop           a ball lands on a switch and stays
##   off s_scoop
##   event some_event     post an MPF event
##   score player value   show this score for a player (the display's copy only)
##   show player name value   show this value for a player (the display's copy only)
##   shot name            save the display as <PINBALL_SHOTS>/name.png
##
## With PINBALL_RECORD naming a folder it also saves the display about twelve
## times a second as <folder>/<clock in ms>.jpg, half size, for tools/clip.py.
##
## The display closes after the last step.

var _steps: PackedStringArray = []
var _folder := ""
var _record := ""       # folder for the display's frames, or none
var _since := 0.0
var _saving := false


func _ready() -> void:
	var path := OS.get_environment("PINBALL_SCRIPT")
	if path == "":
		return
	_folder = OS.get_environment("PINBALL_SHOTS")
	_record = OS.get_environment("PINBALL_RECORD")
	if _record != "":
		DirAccess.make_dir_recursive_absolute(_record)
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_error("director: cannot read %s" % path)
		return
	_steps = file.get_as_text().split("\n", false)
	_play.call_deferred()


func _process(delta: float) -> void:
	if _record == "" or _saving:
		return
	_since += delta
	if _since < 1.0 / 12.0:
		return
	_since = 0.0
	_saving = true
	await RenderingServer.frame_post_draw
	var picture := get_viewport().get_texture().get_image()
	picture.resize(960, 540, Image.INTERPOLATE_BILINEAR)
	picture.save_jpg("%s/%d.jpg" % [_record, int(Time.get_unix_time_from_system() * 1000.0)], 0.85)
	_saving = false


func _play() -> void:
	for raw in _steps:
		var line := raw.strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		var part := line.split(" ", false)
		match part[0]:
			"wait":
				await get_tree().create_timer(float(part[1])).timeout
			"hit":
				MPF.server.send_switch(part[1], 1)
				await get_tree().create_timer(0.12).timeout
				MPF.server.send_switch(part[1], 0)
				await get_tree().create_timer(0.12).timeout
			"on":
				MPF.server.send_switch(part[1], 1)
			"off":
				MPF.server.send_switch(part[1], 0)
			"event":
				MPF.server.send_event(part[1])
			"score":
				# the display's copy only, for pictures: MPF's own score is untouched
				MPF.game.players[int(part[1]) - 1]["score"] = int(part[2])
			"show":
				# show <player> <name> <value>: the display's copy of any player value, for pictures
				MPF.game.players[int(part[1]) - 1][part[2]] = part[3]
			"shot":
				await RenderingServer.frame_post_draw
				var picture := get_viewport().get_texture().get_image()
				picture.save_png("%s/%s.png" % [_folder, part[1]])
				print("director: saved %s.png" % part[1])
			_:
				push_error("director: unknown step '%s'" % line)
	get_tree().notification(NOTIFICATION_WM_CLOSE_REQUEST)
	get_tree().quit()
