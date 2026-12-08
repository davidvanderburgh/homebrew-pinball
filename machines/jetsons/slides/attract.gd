extends MPFSlide
## Attract: the logo, the show's opening on the television, and a start prompt that breathes.

var _time := 0.0


func _ready() -> void:
	$TV/Clip.show_clip(["attract", "idle"])


func _process(delta: float) -> void:
	_time += delta
	var beat := 0.5 + 0.5 * sin(_time * 3.0)
	$Start.modulate = Color(1, 1, 1, 0.55 + 0.45 * beat)
