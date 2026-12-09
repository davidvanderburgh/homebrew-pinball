extends Control
## The part of the monitor that shows through the cabinet's cut-out. Everything
## on the display is drawn inside this, 1920 wide by 960 tall (the stock display
## is 128x64, exactly twice as wide as it is tall), and this places and sizes it on the
## monitor from res://display.cfg:
##
##   [visible]
##   x=0        ; where the cut-out's top left corner is on the monitor, in pixels
##   y=60
##   width=1920 ; how wide the cut-out is on the monitor; the height follows
##
## Measure those on the machine once the monitor is mounted. Outside it is black.

const DESIGN := Vector2(1920, 960)


func _ready() -> void:
	var cfg := ConfigFile.new()
	var x := 0.0
	var y := 60.0
	var wide := 1920.0
	if cfg.load("res://display.cfg") == OK:
		x = float(cfg.get_value("visible", "x", x))
		y = float(cfg.get_value("visible", "y", y))
		wide = float(cfg.get_value("visible", "width", wide))
	position = Vector2(x, y)
	size = DESIGN
	scale = Vector2.ONE * (wide / DESIGN.x)
	clip_contents = true
