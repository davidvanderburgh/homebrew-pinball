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
## times a second as <folder>/<clock in ms>.jpg, half size, and everything it
## plays as <folder>/audio.wav, for tools/clip.py.
##
## The display closes after the last step.

var _steps: PackedStringArray = []
var _folder := ""
var _record := ""       # folder for the display's frames, or none
var _since := 0.0
var _saving := false
var _sound: AudioEffectRecord      # records everything the display plays, for the clip


func _ready() -> void:
	var path := OS.get_environment("PINBALL_SCRIPT")
	if path == "":
		return
	_folder = OS.get_environment("PINBALL_SHOTS")
	_record = OS.get_environment("PINBALL_RECORD")
	if _record != "":
		DirAccess.make_dir_recursive_absolute(_record)
		# the whole sound mix, recorded inside the display: it works with no sound card output at all
		_sound = AudioEffectRecord.new()
		AudioServer.add_bus_effect(AudioServer.get_bus_index("Master"), _sound)
		_sound.set_recording_active(true)
		var began := FileAccess.open(_record + "/audio_start.txt", FileAccess.WRITE)
		began.store_string(str(int(Time.get_unix_time_from_system() * 1000.0)))
		began.close()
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
	if _sound:
		_sound.set_recording_active(false)
		var mix := _sound.get_recording()
		if mix:
			mix.save_to_wav(_record + "/audio.wav")
			print("director: saved audio.wav, %.1f s" % mix.get_length())
	get_tree().notification(NOTIFICATION_WM_CLOSE_REQUEST)
	get_tree().quit()
