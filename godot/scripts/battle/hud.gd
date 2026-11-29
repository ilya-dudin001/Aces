class_name BattleHud
extends Control
## Интерфейс боя: боковые панели (как в игре и на референсе), рамки целей,
## всплывающие надписи, баннеры и итоги. Рисуется целиком в _draw по данным из battle.gd.
## Координаты — кадр 1110×940; поле боя — между панелями (BattleField.RECT_X…).

const OLIVE := Color(0.26, 0.28, 0.21)
const OLIVE_D := Color(0.17, 0.19, 0.14)
const DARK := Color(0.1, 0.11, 0.12, 0.92)
const YELLOW := Color(0.94, 0.78, 0.31)
const WHITE := Color(0.93, 0.93, 0.89)
const GREY := Color(0.6, 0.6, 0.58)
const RED := Color(0.86, 0.27, 0.22)
const GREEN := Color(0.47, 0.78, 0.38)
const BLUE := Color(0.43, 0.63, 0.9)
const ORANGE := Color(0.94, 0.59, 0.2)

var d: Dictionary = {}          # данные кадра от battle.gd
var _font: Font


func _ready() -> void:
	_font = ThemeDB.fallback_font
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Текст; при w <= 0 выравнивание считается от точки pos (по центру / по правому краю).
func _text(pos: Vector2, s: String, fs := 18, col := WHITE, align := HORIZONTAL_ALIGNMENT_LEFT, w := -1.0) -> void:
	if w <= 0.0 and align != HORIZONTAL_ALIGNMENT_LEFT:
		var tw := _font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		pos.x -= tw if align == HORIZONTAL_ALIGNMENT_RIGHT else tw / 2.0
		align = HORIZONTAL_ALIGNMENT_LEFT
		w = -1.0
	draw_string_outline(_font, pos, s, align, w, fs, 4, Color(0, 0, 0, 0.85))
	draw_string(_font, pos, s, align, w, fs, col)


func _panel(r: Rect2, col := OLIVE) -> void:
	draw_rect(r, col)
	draw_rect(r, Color(0, 0, 0, 0.9), false, 2.0)
	for p in [r.position + Vector2(8, 8), r.position + Vector2(r.size.x - 10, 8),
			r.position + Vector2(8, r.size.y - 10), r.position + r.size - Vector2(10, 10)]:
		draw_rect(Rect2(p, Vector2(3, 3)), Color(0.08, 0.09, 0.07))


func _bar(r: Rect2, frac: float, col: Color, segments := 0) -> void:
	draw_rect(r, Color(0.05, 0.05, 0.06))
	draw_rect(Rect2(r.position, Vector2(r.size.x * clamp(frac, 0.0, 1.0), r.size.y)), col)
	if segments > 1:
		for i in range(1, segments):
			var x: float = r.position.x + r.size.x * i / segments
			draw_line(Vector2(x, r.position.y), Vector2(x, r.end.y), Color(0, 0, 0, 0.8), 2.0)
	draw_rect(r, Color(0, 0, 0, 0.9), false, 2.0)


func _draw() -> void:
	if d.is_empty():
		return
	var lx := BattleField.RECT_X
	var rx := BattleField.RECT_X + BattleField.RECT_W
	# --- рамки целей охоты и всплывающие надписи (поверх поля) ---
	for m in d["marks"]:
		var c: Vector2 = m[0]
		var s: float = m[1]
		var col := YELLOW if int(d["t"] * 4.0) % 2 == 0 else ORANGE
		for sx in [-1, 1]:
			for sy in [-1, 1]:
				var corner := c + Vector2(sx * s, sy * s)
				draw_line(corner, corner - Vector2(sx * s * 0.45, 0), col, 3.0)
				draw_line(corner, corner - Vector2(0, sy * s * 0.45), col, 3.0)
	for p in d["popups"]:
		var a: float = clamp(1.4 - p[4] * 1.2, 0.0, 1.0)
		var col: Color = p[3]
		col.a = a
		_text(p[1] + Vector2(0, -p[4] * 30.0), p[0], 26 if p[5] else 18, col, HORIZONTAL_ALIGNMENT_CENTER, 0.0)
	# --- левая панель ---
	_panel(Rect2(0, 0, lx, BattleField.VIEW.y))
	var x := 14.0
	var w := lx - 28.0
	_panel(Rect2(10, 10, lx - 20, 96), OLIVE_D)
	_text(Vector2(0, 66), d["plane_name"], 22, YELLOW, HORIZONTAL_ALIGNMENT_CENTER, lx)
	var y := 140.0
	_text(Vector2(x, y), "БРОНЯ", 16, GREY)
	var hp: float = d["hp_frac"]
	var hpc := GREEN if hp > 0.5 else (ORANGE if hp > 0.25 else RED)
	_text(Vector2(x + w, y), "%d/%d" % [d["hp"], d["hp_max"]], 16, WHITE, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	_bar(Rect2(x, y + 8, w, 14), hp, hpc, 10)
	y += 52
	_text(Vector2(x, y), "ФОРСАЖ  SHIFT", 16, GREY)
	_bar(Rect2(x, y + 8, w, 10), d["wep"], BLUE if not d["wep_on"] else YELLOW)
	y += 44
	_text(Vector2(x, y), "БОЧКА  C", 16, GREY)
	_bar(Rect2(x, y + 8, w, 10), d["roll"], GREEN if d["roll"] >= 1.0 else GREY)
	y += 44
	_text(Vector2(x, y), "АВИАУДАР  X", 16, GREY)
	for i in int(d["strikes"]):
		draw_rect(Rect2(x + i * 22, y + 10, 16, 22), YELLOW)
		draw_rect(Rect2(x + i * 22, y + 10, 16, 22), Color.BLACK, false, 2.0)
	y += 58
	_text(Vector2(x, y), "УСИЛЕНИЕ", 16, GREY)
	for i in int(d["power_max"]):
		var on: bool = i < int(d["power"])
		draw_rect(Rect2(x + i * 22, y + 10, 16, 16), RED if on else Color(0.2, 0.2, 0.2))
		draw_rect(Rect2(x + i * 22, y + 10, 16, 16), Color.BLACK, false, 2.0)
	_text(Vector2(x, BattleField.VIEW.y - 56), "СТРЕЛКИ/WASD — ПОЛЁТ", 13, GREY)
	_text(Vector2(x, BattleField.VIEW.y - 38), "ESC — ПАУЗА · F8 — ОТЛАДКА", 13, GREY)
	_text(Vector2(x, BattleField.VIEW.y - 20), "FPS %d · %s" % [d["fps"], d["preset"]], 13, GREY)
	# --- правая панель ---
	var pw := BattleField.VIEW.x - rx
	_panel(Rect2(rx, 0, pw, BattleField.VIEW.y))
	x = rx + 14.0
	w = pw - 28.0
	draw_rect(Rect2(x - 4, 14, w + 8, 44), DARK)
	_text(Vector2(x, 48), "%08d" % d["score"], 30, WHITE, HORIZONTAL_ALIGNMENT_CENTER, w)
	_text(Vector2(x, 92), "МОНЕТЫ", 16, GREY)
	_text(Vector2(x + w, 92), str(d["coins"]), 18, YELLOW, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	_text(Vector2(x, 120), "СБИТО", 16, GREY)
	_text(Vector2(x + w, 120), str(d["kills"]), 18, WHITE, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	_text(Vector2(x, 148), "КОМБО", 16, GREY)
	if d["combo"] > 1:
		_text(Vector2(x + w, 148), "×%d" % d["combo"], 18, ORANGE, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	# карточка задания
	var cy := 190.0
	draw_rect(Rect2(x - 4, cy, w + 8, 150), Color(0.8, 0.74, 0.58))
	draw_rect(Rect2(x - 4, cy, w + 8, 150), Color.BLACK, false, 2.0)
	_text(Vector2(x, cy + 30), d["mission"], 15, Color(0.2, 0.16, 0.1), HORIZONTAL_ALIGNMENT_CENTER, w)
	_text(Vector2(x, cy + 62), d["goal_name"], 18, Color(0.15, 0.12, 0.08), HORIZONTAL_ALIGNMENT_CENTER, w)
	_text(Vector2(x, cy + 96), d["goal_text"], 24, Color(0.15, 0.12, 0.08), HORIZONTAL_ALIGNMENT_CENTER, w)
	_bar(Rect2(x + 6, cy + 116, w - 12, 14), d["goal_frac"], YELLOW)
	# маршрут
	var ry := BattleField.VIEW.y - 110.0
	_text(Vector2(x, ry), "МАРШРУТ", 16, GREY, HORIZONTAL_ALIGNMENT_CENTER, w)
	_bar(Rect2(x, ry + 14, w, 12), d["route"], GREEN)
	_text(Vector2(x, ry + 54), d["tod"], 15, GREY, HORIZONTAL_ALIGNMENT_CENTER, w)
	# --- баннер, пауза, итоги ---
	var cx := lx
	var cw := BattleField.RECT_W
	if d["banner_t"] > 0.0:
		var a: float = clamp(d["banner_t"], 0.0, 1.0)
		draw_rect(Rect2(cx, 120, cw, 92), Color(0.08, 0.09, 0.07, 0.75 * a))
		_text(Vector2(cx, 160), d["banner"][0], 30, Color(YELLOW, a), HORIZONTAL_ALIGNMENT_CENTER, cw)
		_text(Vector2(cx, 194), d["banner"][1], 18, Color(WHITE, a), HORIZONTAL_ALIGNMENT_CENTER, cw)
	if d["paused"]:
		draw_rect(Rect2(cx, 0, cw, BattleField.VIEW.y), Color(0, 0, 0, 0.45))
		_text(Vector2(cx, 420), "ПАУЗА", 44, YELLOW, HORIZONTAL_ALIGNMENT_CENTER, cw)
		_text(Vector2(cx, 470), "ESC — продолжить · R — заново · Q — на карту", 20, WHITE, HORIZONTAL_ALIGNMENT_CENTER, cw)
	var res: Dictionary = d["result"]
	if not res.is_empty():
		var r := Rect2(cx + 70, 240, cw - 140, 380)
		draw_rect(r, Color(0.22, 0.24, 0.18, 0.96))
		draw_rect(r, Color.BLACK, false, 3.0)
		_text(Vector2(r.position.x, r.position.y + 56), "МИССИЯ ВЫПОЛНЕНА" if res["victory"] else "МИССИЯ ПРОВАЛЕНА",
			34, YELLOW if res["victory"] else RED, HORIZONTAL_ALIGNMENT_CENTER, r.size.x)
		for i in 3:
			var sc := Vector2(r.position.x + r.size.x / 2.0 + (i - 1) * 70.0, r.position.y + 110.0)
			_star(sc, 26.0, YELLOW if i < int(res["stars"]) else Color(0.3, 0.3, 0.3))
		var rows := [["Счёт", str(res["score"])], ["Сбито / уничтожено", str(res["kills"])],
			["Наземных целей", str(res["ground"])], ["Макс. комбо", str(res["combo"])],
			["Монеты", str(res["coins"])], ["Награда за миссию", str(res["reward"])]]
		for i in rows.size():
			var yy: float = r.position.y + 170 + i * 30
			_text(Vector2(r.position.x + 30, yy), rows[i][0], 18, GREY)
			_text(Vector2(r.end.x - 30, yy), rows[i][1], 18, WHITE, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
		_text(Vector2(r.position.x, r.end.y - 18), "итоги вылета…", 18, GREY, HORIZONTAL_ALIGNMENT_CENTER, r.size.x)


func _star(c: Vector2, rad: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for k in 10:
		var a: float = k / 10.0 * TAU - PI / 2.0
		var rr := rad if k % 2 == 0 else rad * 0.45
		pts.append(c + Vector2(cos(a), sin(a)) * rr)
	draw_colored_polygon(pts, col)
	pts.append(pts[0])
	draw_polyline(pts, Color.BLACK, 2.0)
