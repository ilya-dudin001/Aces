extends Control
## Итоги вылета (перенос scenes/debrief.py). Начисление уже сделано в бою
## (Game.apply_result = progress.apply_result); здесь — только показ.

var _stars := 0
var _t := 0.0


func _ready() -> void:
	var win := get_tree().root
	win.content_scale_size = Vector2i(1110, 940)
	win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	theme = UiKit.theme()
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var res: Dictionary = Game.last_result
	var sm: Dictionary = Game.last_summary
	if res.is_empty():
		get_tree().change_scene_to_file.call_deferred("res://scenes/campaign.tscn")
		return
	_stars = int(res["stars"])
	var m: Dictionary = Game.mission_by_id[res["mission"]]
	var win_ok: bool = res["victory"]
	var head := UiKit.label("МИССИЯ ВЫПОЛНЕНА" if win_ok else "МИССИЯ ПРОВАЛЕНА", 44,
		UiKit.YELLOW if win_ok else UiKit.RED, HORIZONTAL_ALIGNMENT_CENTER)
	head.position = Vector2(0, 40)
	head.size = Vector2(1110, 60)
	add_child(head)
	var sub := UiKit.label("%s. %s" % [m["id"], m["name"]], 22, UiKit.WHITE, HORIZONTAL_ALIGNMENT_CENTER)
	sub.position = Vector2(0, 104)
	sub.size = Vector2(1110, 40)
	add_child(sub)
	# статистика боя
	var left := UiKit.card(self, Rect2(60, 230, 470, 300), UiKit.DARK)
	var rows := [["Сбито / уничтожено", str(res["kills"])], ["Наземных целей", str(res["ground"])],
		["Поражено целей", "%d%%" % int(float(res["ratio"]) * 100.0)],
		["Получено урона", "%d%%" % int(float(res["dmg_frac"]) * 100.0)],
		["Макс. комбо", str(res["combo"])], ["Счёт", str(res["score"])]]
	for r in rows:
		left.add_child(_row(r[0], r[1]))
	# награда и опыт
	var right := UiKit.card(self, Rect2(580, 230, 470, 300), UiKit.DARK)
	right.add_child(_row("Собрано в бою", UiKit.money(int(res["coins"])), UiKit.YELLOW))
	right.add_child(_row("Награда за миссию", UiKit.money(int(res["reward"])), UiKit.YELLOW))
	right.add_child(_row("Итого монет", UiKit.money(int(res["coins"]) + int(res["reward"])), UiKit.YELLOW))
	var lvl: Array = Game.level_from_xp(float(Game.S["pilot"]["xp"]))
	right.add_child(_row("Опыт пилота", "+%d · ур. %d" % [int(sm.get("xp", 0)), int(lvl[0])], UiKit.BLUE))
	if int(sm.get("levels", 0)) > 0:
		right.add_child(UiKit.label("НОВЫЙ УРОВЕНЬ! +%d очк. навыков" % int(sm["levels"]), 18, UiKit.GREEN))
	var pname: String = Game.plane_by_id[sm.get("plane", Game.selected())]["short"]
	right.add_child(_row("Опыт " + pname, "+%d" % int(sm.get("plane_xp", 0)), UiKit.BLUE))
	right.add_child(_row("Свободный опыт", "+%d" % int(sm.get("free_xp", 0)), UiKit.GREEN))
	# трофеи, достижения, открытия
	var items := UiKit.card(self, Rect2(60, 560, 990, 220), UiKit.DARK)
	items.add_child(UiKit.label("ТРОФЕИ И НАГРАДЫ", 20, UiKit.YELLOW))
	var n := 0
	if sm.get("chapter_done", false):
		items.add_child(UiKit.label("Глава пройдена! Открыта следующая.", 18, UiKit.YELLOW))
		n += 1
	for c in sm.get("crates", []):
		var part: Dictionary = Game.part_by_id[c["part"]]
		var tag: String = {"new": "новая деталь", "up": "+1 уровень", "max": "+%d монет" % int(c["coins"])}.get(c["result"], "")
		var rar: Dictionary = Game.D["parts"]["rarity"][part["rarity"]]
		var col: Array = rar["col"]
		items.add_child(UiKit.label("Ящик: «%s» (%s) — %s" % [part["name"], rar["name"], tag], 17,
			Color(col[0] / 255.0, col[1] / 255.0, col[2] / 255.0)))
		n += 1
	for a in sm.get("achievements", []):
		items.add_child(UiKit.label("Достижение «%s»: %s" % [a[0]["name"], a[1]], 17, UiKit.YELLOW))
		n += 1
	for u in sm.get("unlocks", []):
		items.add_child(UiKit.label("%s: %s" % [str(u[0]), u[1]], 17, UiKit.BLUE))
		n += 1
	if n == 0:
		items.add_child(UiKit.label("Трофейные ящики падают с крупных целей и боссов, а также за три звезды.", 16, UiKit.GREY))
	# кнопки
	var bar := HBoxContainer.new()
	bar.position = Vector2(60, 820)
	bar.size = Vector2(990, 64)
	add_child(bar)
	var go := UiKit.button("К КАРТЕ", _to_map, 22, 60)
	go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.add_child(go)
	var again := UiKit.button("ПОВТОРИТЬ", _retry, 22, 60)
	again.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.add_child(again)
	var hangar := UiKit.button("АНГАР", _hangar, 22, 60)
	hangar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.add_child(hangar)
	go.grab_focus()


func _row(a: String, b: String, col := UiKit.WHITE) -> HBoxContainer:
	var h := HBoxContainer.new()
	var l := UiKit.label(a, 18, UiKit.GREY)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(l)
	h.add_child(UiKit.label(b, 18, col, HORIZONTAL_ALIGNMENT_RIGHT))
	return h


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, UiKit.VIEW), Color(0.12, 0.13, 0.12))
	draw_rect(Rect2(40, 20, 1030, 890), UiKit.OLIVE)
	draw_rect(Rect2(40, 20, 1030, 890), Color.BLACK, false, 2.0)
	for k in 3:
		var shown := _t > 0.5 + k * 0.4
		UiKit.draw_star(self, Vector2(555 + (k - 1) * 90, 185), 34.0,
			UiKit.YELLOW if (k < _stars and shown) else Color(0.28, 0.28, 0.28))


func _to_map() -> void:
	get_tree().change_scene_to_file("res://scenes/campaign.tscn")


func _retry() -> void:
	get_tree().change_scene_to_file("res://scenes/battle.tscn")


func _hangar() -> void:
	Game.return_scene = "res://scenes/campaign.tscn"
	get_tree().change_scene_to_file("res://scenes/hangar.tscn")
