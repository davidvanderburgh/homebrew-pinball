extends Control
## A game begins: the show's logo bursts onto the television over the opening,
## with the player's number under it, then gets out of the way. hud.gd calls
## play(player, seconds) when the player value intro_on goes to 1
## (core/pincore/picker.py) and stop() when it goes back.

var _time := 0.0
var _run: Tween


func play(player: int, seconds: float) -> void:
	visible = true
	modulate.a = 1.0
	$Who.text = "PLAYER %d" % player
	var middle: Vector2 = size / 2.0
	for node in [$Burst, $Logo]:
		node.pivot_offset = node.size / 2.0
	$Burst.scale = Vector2.ONE * 0.1
	$Burst.modulate.a = 0.0
	$Logo.scale = Vector2.ONE * 0.15
	$Logo.modulate.a = 0.0
	$Logo.rotation = -0.25
	$Who.modulate.a = 0.0
	$Who.position.y = middle.y + 150.0              # kept close under the logo: at full screen only the middle of the picture shows
	$Flash.color.a = 0.9
	if _run:
		_run.kill()
	_run = create_tween().set_parallel(true)
	_run.tween_property($Flash, "color:a", 0.0, 0.5)
	# the starburst opens behind, then the logo lands on it with a bounce
	_run.tween_property($Burst, "scale", Vector2.ONE * 1.25, 0.55).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_run.tween_property($Burst, "modulate:a", 0.9, 0.25)
	_run.tween_property($Logo, "scale", Vector2.ONE, 0.6).set_delay(0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_run.tween_property($Logo, "rotation", 0.0, 0.6).set_delay(0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_run.tween_property($Logo, "modulate:a", 1.0, 0.2).set_delay(0.12)
	_run.tween_property($Who, "modulate:a", 1.0, 0.3).set_delay(0.6)
	_run.tween_property($Who, "position:y", middle.y + 104.0, 0.4).set_delay(0.6).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	# and away, just before the time is up: the logo flies out towards the viewer
	var leave := maxf(0.9, seconds - 0.45)
	_run.tween_property($Logo, "scale", Vector2.ONE * 3.2, 0.4).set_delay(leave).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_run.tween_property(self, "modulate:a", 0.0, 0.4).set_delay(leave)


func stop() -> void:
	if _run:
		_run.kill()
	visible = false


func _process(delta: float) -> void:
	_time += delta
	$Burst.rotation = _time * 0.6