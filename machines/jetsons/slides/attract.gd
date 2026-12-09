extends MPFSlide
## Attract: the logo, the show's opening on the television, and a start prompt that breathes on the console's screen.

var _time := 0.0


func _ready() -> void:
	$TV/Banner.visible = false
	$TV/Clip.show_clip(["attract", "idle"])


func _process(delta: float) -> void:
	_time += delta
	$TV/Star1.rotation = _time * 0.6
	$TV/Star2.rotation = -_time * 0.6
	var beat := 0.5 + 0.5 * sin(_time * 3.0)
	$Players/P1/Text.modulate = Color(1, 1, 1, 0.55 + 0.45 * beat)
	$Players/P2/Text.modulate = $Players/P1/Text.modulate
