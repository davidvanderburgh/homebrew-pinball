extends TextureRect
## A saucer car crossing the sky behind the HUD. It flies right and comes round again.

@export var speed := 60.0


func _process(delta: float) -> void:
	position.x += speed * delta
	if position.x > 1920.0:
		position.x = -size.x - randf() * 900.0
