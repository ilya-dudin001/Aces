extends Control
## Кампания: обзорная карта глав и карта главы с ветвящимися миссиями (перенос scenes/campaign.py).
## Карта рисуется в _draw по контурам суши из game.json; справа — брифинг и кнопки.

const MAP := Rect2(20, 80, 740, 820)          # область карты в кадре 1110×940

var chapter := 0                               # 0 — обзор глав, иначе номер главы
var sel := 0
var _pos := {}                                 # миссия → точка на экране (режим главы)
var _panel: VBoxContainer
var _title: Label
var _top: Label
var _t := 0.0


func _ready() -> void:
	var win := get_tree().root
	win.content_scale_size = Vector2i(1110, 940)
	win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	theme = UiKit.theme()
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_title = UiKit.label("", 30, UiKit.YELLOW)
	_title.position = Vector2(24, 18)
	_title.size = Vector2(760, 50)
	add_child(_title)
	_top = UiKit.label("", 20, UiKit.WHITE, HORIZONTAL_ALIGNMENT_RIGHT)
	_top.position = Vector2(700, 24)
	_top.size = Vector2(390, 40)
	add_child(_top)
	_panel = UiKit.card(self, Rect2(776, 80, 314, 820), UiKit.DARK)
	var m: String = Game.mission
	if Game.mission_by_id.has(m) and Game.chapter_unlocked(int(Game.mission_by_id[m]["chapter"])):
		_open_chapter(int(Game.mission_by_id[m]["chapter"]), m)
	else:
		_open_overview()


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


# ---------------------------------------------------------------- режимы
func _open_overview(cid := 1) -> void:
	chapter = 0
	sel = cid - 1
	_build_panel()


func _open_chapter(cid: int, mid := "") -> void:
	chapter = cid
	var ms: Array = Game.chapter_by_id[cid]["missions"]
	sel = 0
	if mid != "" and mid in ms:
		sel = ms.find(mid)
	else:
		for i in ms.size():
			if Game.mission_unlocked(ms[i]) and Game.stars(ms[i]) == 0:
				sel = i
				break
	_layout()
	_build_panel()


func _layout() -> void:
	_pos.clear()
	var ch: Dictionary = Game.chapter_by_id[chapter]
	var depth := {}
	for mid in ch["missions"]:
		var req: Array = Game.mission_by_id[mid]["req"]
		var d := 0
		for r in req:
			if depth.has(r):
				d = maxi(d, int(depth[r]) + 1)
		depth[mid] = d
	var cols := {}
	for mid in ch["missions"]:
		var d: int = depth[mid]
		if not cols.has(d):
			cols[d] = []
		cols[d].append(mid)
	var maxd := 0
	for d in cols:
		maxd = maxi(maxd, int(d))
	for d in cols:
		var ids: Array = cols[d]
		for i in ids.size():
			var x: float = MAP.position.x + 90.0 + float(d) * (MAP.size.x - 180.0) / maxf(1.0, maxd)
			var y: float = MAP.position.y + MAP.size.y / 2.0 + (i - (ids.size() - 1) / 2.0) * 190.0
			y += sin(float(d) * 1.7 + chapter) * 60.0
			_pos[ids[i]] = Vector2(x, y)


func _items() -> Array:
	if chapter == 0:
		return Game.D["campaign"]["chapters"]
	return Game.chapter_by_id[chapter]["missions"]


# ---------------------------------------------------------------- панель справа
func _clear_panel() -> void:
	for c in _panel.get_children():
		_panel.remove_child(c)
		c.queue_free()


func _build_panel() -> void:
	_clear_panel()
	_top.text = "МОНЕТЫ %s   ·   ЗВЁЗДЫ %d" % [UiKit.money(Game.coins()), Game.total_stars()]
	if chapter == 0:
		var ch: Dictionary = Game.D["campaign"]["chapters"][sel]
		var cid := int(ch["id"])
		_title.text = "КАМПАНИЯ"
		_panel.add_child(UiKit.label("ГЛАВА %d · %s" % [cid, ch["years"]], 18, UiKit.GREY))
		_panel.add_child(UiKit.label(str(ch["name"]).to_upper(), 26, UiKit.YELLOW))
		_panel.add_child(UiKit.label(ch["desc"], 18))
		var n: int = (ch["missions"] as Array).size()
		_panel.add_child(UiKit.label("Звёзды: %d из %d" % [Game.chapter_stars(cid), n * 3], 18, UiKit.WHITE))
		var playable := 0
		for mid in ch["missions"]:
			if Game.mission_by_id[mid]["playable"]:
				playable += 1
		_panel.add_child(UiKit.label("В 3D готово миссий: %d из %d" % [playable, n], 16, UiKit.GREY))
		_spacer()
		var open := UiKit.button("ОТКРЫТЬ ГЛАВУ" if Game.chapter_unlocked(cid) else "ЗАКРЫТО", _confirm)
		open.disabled = not Game.chapter_unlocked(cid)
		_panel.add_child(open)
		_panel.add_child(UiKit.button("АНГАР", _hangar))
		_panel.add_child(UiKit.button("В МЕНЮ", _back))
		if not open.disabled:
			open.grab_focus()
		return
	var ch2: Dictionary = Game.chapter_by_id[chapter]
	_title.text = "ГЛАВА %d: %s" % [chapter, str(ch2["name"]).to_upper()]
	var mid: String = ch2["missions"][sel]
	var m: Dictionary = Game.mission_by_id[mid]
	var mt: Dictionary = Game.D["campaign"]["types"][m["type"]]
	_panel.add_child(UiKit.label("%s · %s · %s" % [mid, str(mt["name"]).to_upper(), m["date"]], 16, UiKit.GREY))
	_panel.add_child(UiKit.label(str(m["name"]).to_upper(), 24, UiKit.YELLOW))
	_panel.add_child(UiKit.label(m["brief"], 16))
	var w: String = Game.D["campaign"]["times"][m["time"]] + ", " + str(Game.D["campaign"]["weather"][m["weather"]]).to_lower()
	_panel.add_child(UiKit.label("ПОГОДА: " + w, 16, UiKit.WHITE))
	if m["boss"] != null:
		_panel.add_child(UiKit.label("БОСС: " + str(Game.D["boss_names"][m["boss"]]), 16, UiKit.RED))
	var foes := []
	for a in m["air"]:
		foes.append(Game.D["air"][a[0]]["name"])
	_panel.add_child(UiKit.label("ПРОТИВНИК: " + ", ".join(PackedStringArray(foes)), 16, UiKit.WHITE))
	var st := Game.stars(mid)
	var texts: Array = m["star_texts"]
	for k in texts.size():
		_panel.add_child(UiKit.label(("+ " if k < st else "- ") + str(texts[k]), 16, UiKit.YELLOW if k < st else UiKit.GREY))
	_panel.add_child(UiKit.label("НАГРАДА: %s" % UiKit.money(int(m["reward"])), 18, UiKit.YELLOW))
	_spacer()
	var status := ""
	if not Game.mission_unlocked(mid):
		status = "Закрыто: пройдите предыдущую миссию."
	elif not m["playable"]:
		status = "Этот тип задания в 3D-версии ещё не перенесён."
	elif not Game.mission_baked(mid):
		status = "Миссия не запечена:\npython -m tools.voxel.bake --mission=%s" % mid
	if status != "":
		_panel.add_child(UiKit.label(status, 16, UiKit.RED))
	_panel.add_child(UiKit.button("СЛОЖНОСТЬ: " + str(Game.D["difficulty"][Game.difficulty()]["name"]).to_upper(),
		_cycle_difficulty, 18, 40))
	_panel.add_child(UiKit.button("САМОЛЁТ: " + str(Game.plane_by_id[Game.selected()]["short"]), _hangar, 18, 40))
	var go := UiKit.button("В БОЙ!", _confirm, 26, 60)
	go.disabled = status != ""
	_panel.add_child(go)
	_panel.add_child(UiKit.button("К ГЛАВАМ", _back, 18, 40))
	if not go.disabled:
		go.grab_focus()


func _spacer() -> void:
	var c := Control.new()
	c.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_panel.add_child(c)


# ---------------------------------------------------------------- действия
func _confirm() -> void:
	if chapter == 0:
		var cid := int(Game.D["campaign"]["chapters"][sel]["id"])
		if Game.chapter_unlocked(cid):
			_open_chapter(cid)
		return
	var mid: String = Game.chapter_by_id[chapter]["missions"][sel]
	var m: Dictionary = Game.mission_by_id[mid]
	if Game.mission_unlocked(mid) and m["playable"] and Game.mission_baked(mid):
		Game.mission = mid
		Game.S["stats"]["flights"] = int(Game.S["stats"].get("flights", 0)) + 1
		Game.write()
		get_tree().change_scene_to_file("res://scenes/battle.tscn")


func _back() -> void:
	if chapter == 0:
		get_tree().change_scene_to_file("res://scenes/main_menu.tscn")
	else:
		_open_overview(chapter)


func _hangar() -> void:
	if chapter != 0:
		Game.mission = Game.chapter_by_id[chapter]["missions"][sel]
	Game.return_scene = "res://scenes/campaign.tscn"
	get_tree().change_scene_to_file("res://scenes/hangar.tscn")


func _cycle_difficulty() -> void:
	Game.S["settings"]["difficulty"] = (Game.difficulty() + 1) % 3
	Game.write()
	_build_panel()


func _unhandled_input(event: InputEvent) -> void:
	var n := _items().size()
	if event.is_action_pressed("ui_left"):
		sel = (sel - 1 + n) % n
		_build_panel()
	elif event.is_action_pressed("ui_right"):
		sel = (sel + 1) % n
		_build_panel()
	elif event.is_action_pressed("ui_cancel"):
		_back()


func _gui_input(event: InputEvent) -> void:
	var mb := event as InputEventMouseButton
	if mb == null or not mb.pressed or mb.button_index != MOUSE_BUTTON_LEFT:
		return
	var items := _items()
	for i in items.size():
		var p := _item_pos(i)
		if p.distance_to(mb.position) < 34.0:
			if i == sel:
				_confirm()
			else:
				sel = i
				_build_panel()
			return


func _item_pos(i: int) -> Vector2:
	if chapter == 0:
		var c: Array = Game.D["campaign"]["ch_center"][str(int(Game.D["campaign"]["chapters"][i]["id"]))]
		return _map_xform(Vector2(c[0], c[1]))
	return _pos[Game.chapter_by_id[chapter]["missions"][i]]


# ---------------------------------------------------------------- карта
## Карта: единицы штабной карты игры (404×306) → область MAP; в главе — приближение.
func _map_xform(p: Vector2) -> Vector2:
	var ms: Array = Game.D["campaign"]["map_size"]
	var msz := Vector2(ms[0], ms[1])
	if chapter == 0:
		var k: float = minf(MAP.size.x / msz.x, MAP.size.y / msz.y)
		var off := MAP.position + (MAP.size - msz * k) / 2.0
		return off + p * k
	var c: Array = Game.D["campaign"]["ch_center"][str(chapter)]
	var k2: float = minf(MAP.size.x / msz.x, MAP.size.y / msz.y) * 2.4
	return MAP.get_center() + (p - Vector2(c[0], c[1])) * k2


func _draw() -> void:
	var bg := Color(0.12, 0.13, 0.12)
	draw_rect(Rect2(Vector2.ZERO, UiKit.VIEW), bg)
	draw_rect(MAP, Color(0.52, 0.63, 0.66))
	# суша (в главе — с приближением; всё, что вылезло за карту, закрывается рамкой ниже)
	for poly in Game.D["campaign"]["land"]:
		var pts := PackedVector2Array()
		for q in poly:
			pts.append(_map_xform(Vector2(q[0], q[1])))
		draw_colored_polygon(pts, Color(0.77, 0.71, 0.54))
		pts.append(pts[0])
		draw_polyline(pts, Color(0.36, 0.31, 0.22), 2.0)
	# сетка
	for i in range(1, 8):
		var x: float = MAP.position.x + MAP.size.x * i / 8.0
		draw_line(Vector2(x, MAP.position.y), Vector2(x, MAP.end.y), Color(0, 0, 0, 0.08), 1.0)
	for i in range(1, 9):
		var y: float = MAP.position.y + MAP.size.y * i / 9.0
		draw_line(Vector2(MAP.position.x, y), Vector2(MAP.end.x, y), Color(0, 0, 0, 0.08), 1.0)
	# рамка: закрывает сушу за краями карты
	var o := MAP.grow(8)
	draw_rect(Rect2(0, 0, UiKit.VIEW.x, o.position.y), bg)
	draw_rect(Rect2(0, o.end.y, UiKit.VIEW.x, UiKit.VIEW.y - o.end.y), bg)
	draw_rect(Rect2(0, 0, o.position.x, UiKit.VIEW.y), bg)
	draw_rect(Rect2(o.end.x, 0, UiKit.VIEW.x - o.end.x, UiKit.VIEW.y), bg)
	draw_rect(Rect2(o.position, Vector2(o.size.x, 8)), UiKit.OLIVE)
	draw_rect(Rect2(o.position.x, o.end.y - 8, o.size.x, 8), UiKit.OLIVE)
	draw_rect(Rect2(o.position, Vector2(8, o.size.y)), UiKit.OLIVE)
	draw_rect(Rect2(o.end.x - 8, o.position.y, 8, o.size.y), UiKit.OLIVE)
	draw_rect(o, Color.BLACK, false, 2.0)
	var font := ThemeDB.fallback_font
	if chapter == 0:
		var chs: Array = Game.D["campaign"]["chapters"]
		for i in chs.size():
			var cid := int(chs[i]["id"])
			var p := _item_pos(i)
			var un := Game.chapter_unlocked(cid)
			var col := Color(0.24, 0.47, 0.24) if Game.stars(Game.chapter_final(cid)) > 0 else (Color(0.78, 0.2, 0.16) if un else Color(0.35, 0.35, 0.35))
			_node(p, 26.0 + (4.0 if i == sel else 0.0), col, i == sel)
			draw_string(font, p + Vector2(-8, 9), str(cid), HORIZONTAL_ALIGNMENT_LEFT, -1, 26, Color.WHITE)
			draw_string_outline(font, p + Vector2(-90, 56), str(chs[i]["name"]).to_upper(), HORIZONTAL_ALIGNMENT_CENTER, 180, 16, 4, Color.BLACK)
			draw_string(font, p + Vector2(-90, 56), str(chs[i]["name"]).to_upper(), HORIZONTAL_ALIGNMENT_CENTER, 180, 16, UiKit.WHITE)
			var n: int = (chs[i]["missions"] as Array).size()
			draw_string(font, p + Vector2(-90, 76), "%d / %d" % [Game.chapter_stars(cid), n * 3], HORIZONTAL_ALIGNMENT_CENTER, 180, 15, UiKit.YELLOW)
		return
	var ms: Array = Game.chapter_by_id[chapter]["missions"]
	for mid in ms:
		for r in Game.mission_by_id[mid]["req"]:
			if _pos.has(r):
				var done := Game.stars(r) > 0
				_dashed(_pos[r], _pos[mid], Color(0.67, 0.16, 0.12) if done else Color(0.31, 0.29, 0.26))
	for i in ms.size():
		var mid: String = ms[i]
		var m: Dictionary = Game.mission_by_id[mid]
		var p: Vector2 = _pos[mid]
		var un := Game.mission_unlocked(mid)
		var st := Game.stars(mid)
		var col := Color(0.24, 0.47, 0.24) if st > 0 else (Color(0.78, 0.2, 0.16) if un else Color(0.35, 0.35, 0.35))
		if not m["playable"] and st == 0:
			col = col.darkened(0.35)
		var final: bool = i == ms.size() - 1
		_node(p, (30.0 if final else 24.0) + (4.0 if i == sel else 0.0), col, i == sel)
		draw_string_outline(font, p + Vector2(-60, 54), mid, HORIZONTAL_ALIGNMENT_CENTER, 120, 18, 4, Color.BLACK)
		draw_string(font, p + Vector2(-60, 54), mid, HORIZONTAL_ALIGNMENT_CENTER, 120, 18, UiKit.WHITE)
		var tname: String = Game.D["campaign"]["types"][m["type"]]["name"]
		draw_string(font, p + Vector2(-12, 7), tname.substr(0, 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color.WHITE)
		for k in 3:
			UiKit.draw_star(self, p + Vector2(-22 + k * 22, 70), 8.0, UiKit.YELLOW if k < st else Color(0.3, 0.3, 0.3))
		if not m["playable"]:
			draw_string(font, p + Vector2(-60, -36), "нет в 3D", HORIZONTAL_ALIGNMENT_CENTER, 120, 14, UiKit.GREY)


func _node(p: Vector2, r: float, col: Color, selected: bool) -> void:
	if selected:
		draw_arc(p, r + 8.0 + sin(_t * 5.0) * 2.0, 0, TAU, 40, UiKit.YELLOW, 3.0)
	draw_circle(p, r + 2.0, Color.BLACK)
	draw_circle(p, r, col)


func _dashed(a: Vector2, b: Vector2, col: Color) -> void:
	var n := int(a.distance_to(b) / 12.0)
	for k in n:
		if k % 2 == 0:
			draw_line(a.lerp(b, float(k) / n), a.lerp(b, float(k + 1) / n), col, 4.0)
