class_name UiKit
## Интерфейс в стиле игры: оливковые панели «приборной доски», тёмная рамка,
## жёлтые акценты. Тема и мелкие помощники для экранов (меню, кампания, ангар, итоги).
## Все экраны — кадр 1110×940 (пропорции задаёт Game/mission_view).

const OLIVE := Color(0.26, 0.28, 0.21)
const OLIVE_L := Color(0.36, 0.38, 0.26)
const OLIVE_D := Color(0.17, 0.19, 0.14)
const DARK := Color(0.11, 0.12, 0.13, 0.94)
const PAPER := Color(0.81, 0.76, 0.63)
const INK := Color(0.16, 0.13, 0.09)
const YELLOW := Color(0.94, 0.78, 0.31)
const WHITE := Color(0.93, 0.93, 0.89)
const GREY := Color(0.62, 0.62, 0.6)
const DGREY := Color(0.4, 0.4, 0.39)
const RED := Color(0.86, 0.27, 0.22)
const GREEN := Color(0.47, 0.78, 0.38)
const BLUE := Color(0.43, 0.63, 0.9)
const VIEW := Vector2(1110, 940)

static var _theme: Theme


static func box(bg: Color, border := Color(0.05, 0.05, 0.04), w := 2, pad := 10) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(w)
	sb.set_content_margin_all(pad)
	return sb


static func theme() -> Theme:
	if _theme:
		return _theme
	var t := Theme.new()
	t.default_font_size = 20
	t.set_stylebox("normal", "Button", box(OLIVE))
	t.set_stylebox("hover", "Button", box(OLIVE_L, YELLOW))
	t.set_stylebox("pressed", "Button", box(OLIVE_D, YELLOW))
	t.set_stylebox("focus", "Button", box(Color(0, 0, 0, 0), YELLOW, 3))
	t.set_stylebox("disabled", "Button", box(Color(0.2, 0.21, 0.2)))
	t.set_color("font_color", "Button", WHITE)
	t.set_color("font_hover_color", "Button", YELLOW)
	t.set_color("font_focus_color", "Button", YELLOW)
	t.set_color("font_pressed_color", "Button", YELLOW)
	t.set_color("font_disabled_color", "Button", DGREY)
	t.set_color("font_color", "Label", WHITE)
	t.set_color("font_outline_color", "Label", Color(0, 0, 0, 0.85))
	t.set_constant("outline_size", "Label", 4)
	t.set_stylebox("panel", "PanelContainer", box(OLIVE))
	t.set_stylebox("panel", "Panel", box(OLIVE))
	t.set_constant("separation", "VBoxContainer", 8)
	t.set_constant("separation", "HBoxContainer", 8)
	_theme = t
	return t


## Корневой Control экрана во весь кадр с темой игры.
static func root(parent: Node) -> Control:
	var layer := CanvasLayer.new()
	parent.add_child(layer)
	var c := Control.new()
	c.theme = theme()
	c.set_anchors_preset(Control.PRESET_FULL_RECT)
	c.mouse_filter = Control.MOUSE_FILTER_PASS
	layer.add_child(c)
	return c


static func label(text: String, size := 20, col := WHITE, align := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.horizontal_alignment = align
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


static func button(text: String, cb: Callable, size := 22, min_h := 52.0) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", size)
	b.custom_minimum_size = Vector2(0, min_h)
	b.pressed.connect(cb)
	return b


static func panel(bg := OLIVE, pad := 12) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", box(bg, Color(0.05, 0.05, 0.04), 2, pad))
	return p


## Панель в прямоугольнике кадра (x, y, w, h) с вертикальным списком внутри.
static func card(parent: Control, r: Rect2, bg := OLIVE, pad := 14) -> VBoxContainer:
	var p := panel(bg, pad)
	p.position = r.position
	p.size = r.size
	parent.add_child(p)
	var v := VBoxContainer.new()
	p.add_child(v)
	return v


static func money(v: int) -> String:
	var s := str(abs(v))
	var out := ""
	while s.length() > 3:
		out = " " + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	return ("-" if v < 0 else "") + s + out


## Звезда для _draw (шрифт может не содержать «★»).
static func draw_star(ci: CanvasItem, c: Vector2, rad: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for k in 10:
		var a: float = k / 10.0 * TAU - PI / 2.0
		var rr: float = rad if k % 2 == 0 else rad * 0.45
		pts.append(c + Vector2(cos(a), sin(a)) * rr)
	ci.draw_colored_polygon(pts, col)
	pts.append(pts[0])
	ci.draw_polyline(pts, Color(0, 0, 0, 0.9), 1.5)
