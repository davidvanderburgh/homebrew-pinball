extends Node
## How loud the display plays, and whether it plays at all.
##
## Two machine values say: master_volume (0 to 1; the service menu's Volume screen and the dev console's
## slider set it) and pincore_mute (1 for silence; the dev console's Mute box). Both are kept over a restart.
## Nothing else in the display reads them, so this is where a volume becomes a sound level.

var _was := ""


func _process(_delta: float) -> void:
	var vars: Dictionary = MPF.game.machine_vars
	var said = vars.get("master_volume", 1.0)
	var level := clampf(float(said), 0.0, 1.0) if typeof(said) in [TYPE_FLOAT, TYPE_INT] else 1.0
	var mute := str(vars.get("pincore_mute", 0)) == "1"
	var now := "%.3f|%s" % [level, mute]
	if now == _was:
		return
	_was = now
	var bus := AudioServer.get_bus_index("Master")
	AudioServer.set_bus_volume_db(bus, linear_to_db(maxf(level * level, 0.00001)))      # squared: half way sounds about half as loud
	AudioServer.set_bus_mute(bus, mute or level <= 0.0)
