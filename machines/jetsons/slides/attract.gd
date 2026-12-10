extends MPFSlide
## Attract: the logo, the show's opening on the television, and a start prompt that breathes on the score bar.

var _time := 0.0
static var _game_display: Resource      # the game's display, loaded ahead while nobody is playing


func _ready() -> void:
	$View/TV/Card.visible = false
	$View/TV/Menu.visible = false
	$View/TV/Bonus.visible = false
	$View/TV/Who.visible = false
	$View/TV/Intro.visible = false
	$View/TV/Initials.visible = false
	$View/TV/Clip.show_clip(["attract", "idle"])
	preload("res://slides/traffic.gd").new().start($View, [[20.0, 760.0, 1.0]], 30.0, 96.0)       # the whole sky shows here, and nearer
	if _game_display == null:
		ResourceLoader.load_threaded_request("res://slides/base.tscn")


func _process(delta: float) -> void:
	_time += delta
	if _game_display == null and ResourceLoader.load_threaded_get_status("res://slides/base.tscn") == ResourceLoader.THREAD_LOAD_LOADED:
		_game_display = ResourceLoader.load_threaded_get("res://slides/base.tscn")     # kept, so the game finds it loaded
	# both flippers held: the game menu takes the television (core/pincore/challenge.py)
	var challenge := str(MPF.game.machine_vars.get("pincore_challenge", ""))
	$View/TV/Menu.visible = challenge != ""
	if challenge != "":
		var cut := challenge.find("|")
		var heading := str(MPF.game.machine_vars.get("pincore_challenge_title", "Choose a game|")).split("|")
		$View/TV/Menu.show_list(challenge.substr(cut + 1), int(challenge.substr(0, cut)), heading[0],
				heading[1] if heading.size() > 1 else "")
		$View/TV/Boards.visible = false
		return
	var vars: Dictionary = MPF.game.machine_vars
	$View/TV/Boards.tick(delta, str(vars.get("pincore_records", "")), str(vars.get("pincore_players", "")),
			str(vars.get("pincore_trophies", "")), int(vars.get("pincore_attract_step", 0)), str(vars.get("pincore_guide", "")))
	var beat := 0.5 + 0.5 * sin(_time * 3.0)
	$View/Bar/P1/Text.modulate = Color(1, 1, 1, 0.55 + 0.45 * beat)
	$View/Bar/P2/Text.modulate = $View/Bar/P1/Text.modulate
