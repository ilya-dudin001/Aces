extends Node
## Главное меню поверх облёта миссии (mission_view в фоновом режиме).

const MissionView := preload("res://scenes/mission_view.tscn")

var _status: Label
var _settings: VBoxContainer
var _main: VBoxContainer
var _diff_btn: Button


func _ready() -> void:
	if FileAccess.file_exists("res://assets/voxel/missions/1-3/level.json"):
		var bg = MissionView.instantiate()
		bg.demo = true
		add_child(bg)
	else:
		var env := WorldEnvironment.new()
		env.environment = Environment.new()
		env.environment.background_mode = Environment.BG_COLOR
		env.environment.background_color = Color(0.12, 0.13, 0.12)
		add_child(env)
	_set_aspect()
	var ui := UiKit.root(self)
	var title := UiKit.label("АСЫ НЕБА", 84, UiKit.YELLOW)
	title.position = Vector2(60, 70)
	title.size = Vector2(700, 100)
	ui.add_child(title)
	var sub := UiKit.label("1944 · ВОКСЕЛЬНАЯ ВЕРСИЯ", 26, UiKit.WHITE)
	sub.position = Vector2(66, 170)
	sub.size = Vector2(700, 40)
	ui.add_child(sub)
	_main = UiKit.card(ui, Rect2(60, 260, 380, 480), UiKit.OLIVE)
	var first := UiKit.button("КАМПАНИЯ", _go.bind("res://scenes/campaign.tscn"))
	_main.add_child(first)
	_main.add_child(UiKit.button("АНГАР", _go.bind("res://scenes/hangar.tscn")))
	var soon := ["ИССЛЕДОВАНИЯ", "ОСНАЩЕНИЕ", "ПИЛОТ"]
	for s in soon:
		var b := UiKit.button(s + "  · скоро", func(): pass)
		b.disabled = true
		_main.add_child(b)
	_main.add_child(UiKit.button("НАСТРОЙКИ", _toggle_settings))
	_main.add_child(UiKit.button("ВЫХОД", func(): get_tree().quit()))
	first.grab_focus()
	# карточка игрока
	var card := UiKit.card(ui, Rect2(720, 520, 340, 220), UiKit.DARK)
	_status = UiKit.label("", 20)
	card.add_child(_status)
	_settings = UiKit.card(ui, Rect2(460, 260, 400, 220), UiKit.OLIVE)
	_settings.get_parent().visible = false
	_refresh()
	if not Game.ok:
		var warn := UiKit.label("Нет данных игры: выполните  python -m tools.voxel.bake  из корня репозитория",
			20, UiKit.RED)
		warn.position = Vector2(60, 780)
		warn.size = Vector2(1000, 60)
		ui.add_child(warn)


func _set_aspect() -> void:
	var win := get_tree().root
	win.content_scale_size = Vector2i(1110, 940)
	win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP


func _refresh() -> void:
	if not Game.ok:
		return
	var p: Dictionary = Game.plane_by_id[Game.selected()]
	var lvl: Array = Game.level_from_xp(float(Game.S["pilot"]["xp"]))
	_status.text = "САМОЛЁТ: %s\nПИЛОТ: уровень %d\nМОНЕТЫ: %s\nЗВЁЗДЫ: %d из %d\nСЛОЖНОСТЬ: %s" % [
		p["short"], int(lvl[0]), UiKit.money(Game.coins()), Game.total_stars(),
		(Game.D["campaign"]["missions"] as Array).size() * 3,
		str(Game.D["difficulty"][Game.difficulty()]["name"])]
	if _diff_btn == null:
		_settings.add_child(UiKit.label("НАСТРОЙКИ", 24, UiKit.YELLOW))
		_diff_btn = UiKit.button("", _cycle_difficulty)
		_settings.add_child(_diff_btn)
		_settings.add_child(UiKit.label("Качество графики меняется в бою клавишами F1–F7.", 16, UiKit.GREY))
	_diff_btn.text = "СЛОЖНОСТЬ: " + str(Game.D["difficulty"][Game.difficulty()]["name"]).to_upper()


func _cycle_difficulty() -> void:
	Game.S["settings"]["difficulty"] = (Game.difficulty() + 1) % 3
	Game.write()
	_refresh()


func _toggle_settings() -> void:
	var p := _settings.get_parent() as Control
	p.visible = not p.visible


func _go(path: String) -> void:
	if not Game.ok:
		return
	Game.return_scene = "res://scenes/main_menu.tscn"
	get_tree().change_scene_to_file(path)
