extends Control
## The part of the monitor that shows through the cabinet's cut-out. Everything
## on the display is drawn inside this, 1920 wide by 960 tall (the stock display
## is 128x64, exactly twice as wide as it is tall), and this places and sizes it on the
## monitor from res://display.cfg:
##
##   [visible]
##   x=36       ; where the cut-out's top left corner is on the monitor, in pixels
##   y=78
##   width=1848 ; how wide the cut-out is on the monitor; the height follows
##
## The service menu's Screen size changes all of it on the machine. Outside it is black.

const DESIGN := Vector2(1920, 960)


var _fit := "?"
var _built_in := Rect2(0, 60, 1920, 960)


func _ready() -> void:
	var cfg := ConfigFile.new()
	var x := 0.0
	var y := 60.0
	var wide := 1920.0
	if cfg.load("res://display.cfg") == OK:
		x = float(cfg.get_value("visible", "x", x))
		y = float(cfg.get_value("visible", "y", y))
		wide = float(cfg.get_value("visible", "width", wide))
	_built_in = Rect2(x, y, wide, wide / 2.0)
	size = DESIGN
	clip_contents = true
	_place()


## The operator's own size and place (the service menu's Screen size, core/pincore/service.py) wins
## over display.cfg: the machine value screen_fit, "x,y,width,height" in the monitor's pixels.
func _process(_delta: float) -> void:
	_place()


func _place() -> void:
	var fit := str(MPF.game.machine_vars.get("screen_fit", ""))
	if fit == _fit:
		return
	_fit = fit
	var at := _built_in
	var parts := fit.split(",")
	if parts.size() == 4 and float(parts[2]) > 0 and float(parts[3]) > 0:
		at = Rect2(float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3]))
	position = at.position
	scale = at.size / DESIGN
