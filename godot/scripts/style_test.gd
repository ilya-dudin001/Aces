extends Node3D
## Проба воксельного стиля (этап 0): кадр боя как на референсе.
## Ассеты: python -m tools.voxel.bake (из корня репозитория) → res://assets/voxel/.
## Сцена совпадает с проверочным рендером tools/voxel (three.js): те же координаты,
## камера, солнце и расстановка. Мир: 1 ед. = 1 px старой игры, Y вверх, −Z вперёд.

const ASSETS := "res://assets/voxel/"
const ALT := 44.0                       # высота плоскости полёта над землёй

@export var pitch_deg := 38.0           # наклон камеры от вертикали
@export var distance := 290.0
@export var fov := 40.0
@export var plane_scale := 1.3

var _spin: Array[Node3D] = []
var _bullets: Array = []                # [узел, скорость, точка старта]
var _explosion: Node3D
var _t := 0.0


func _ready() -> void:
	_setup_environment()
	_setup_camera()
	_setup_sun()
	var world := _spawn("normandy_test.glb")
	if world == null:
		push_error("Нет ассетов: выполните python -m tools.voxel.bake из корня репозитория")
		return
	add_child(world)
	_prepare(world)
	_spawn_planes()
	_spawn_effects(world)


# ---------------------------------------------------------------- окружение
func _setup_environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.62, 0.72, 0.78)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.8, 0.86, 1.0)
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.05
	env.glow_enabled = true            # светятся только пули, вспышки и взрыв
	env.glow_intensity = 0.8
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.1
	env.adjustment_enabled = true      # тёплая насыщенная картинка
	env.adjustment_saturation = 1.2
	env.adjustment_contrast = 1.05
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)


func _setup_camera() -> void:
	var cam := Camera3D.new()
	cam.fov = fov
	cam.far = 2000.0
	var attrs := CameraAttributesPractical.new()
	attrs.dof_blur_far_enabled = true  # «миниатюра»: размытие дальнего плана сверху кадра
	attrs.dof_blur_far_distance = 330.0
	attrs.dof_blur_far_transition = 140.0
	attrs.dof_blur_amount = 0.1
	cam.attributes = attrs
	add_child(cam)
	var target := Vector3(0.0, ALT * 0.6, 0.0)
	var p := deg_to_rad(pitch_deg)
	cam.look_at_from_position(target + Vector3(0.0, distance * cos(p), distance * sin(p)), target)
	cam.current = true


func _setup_sun() -> void:
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.89, 0.74)
	sun.light_energy = 1.7
	sun.shadow_enabled = true
	sun.shadow_blur = 1.5
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 700.0
	add_child(sun)
	sun.look_at_from_position(Vector3(-140.0, 220.0, 90.0), Vector3.ZERO)


# ---------------------------------------------------------------- модели
func _spawn(file: String) -> Node3D:
	var path := ASSETS + file
	if not ResourceLoader.exists(path):
		return null
	return (load(path) as PackedScene).instantiate() as Node3D


## Цвет вокселей хранится в вершинах: включаем его в материалах из glTF.
func _prepare(root: Node) -> void:
	for n in root.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		for i in mi.mesh.get_surface_count():
			var src := mi.get_active_material(i)
			var m := StandardMaterial3D.new()
			m.vertex_color_use_as_albedo = true
			m.roughness = 0.9
			var nm := src.resource_name if src else ""
			if nm == "voxel_water":
				m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				m.albedo_color = Color(1, 1, 1, 0.8)
				m.roughness = 0.25
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			elif nm == "voxel_glass":
				m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				m.albedo_color = Color(1, 1, 1, 0.75)
				m.roughness = 0.15
				m.metallic = 0.2
			mi.set_surface_override_material(i, m)
		if mi.name == "Terrain":
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _plane(id: String, pos: Vector3, rot: Vector3, prop_r: float) -> Node3D:
	var p := _spawn("planes/%s.glb" % id)
	add_child(p)
	_prepare(p)
	p.position = pos
	p.rotation = rot
	p.scale = Vector3.ONE * plane_scale
	for n in p.find_children("Prop*", "", true, false):
		var hub := n as Node3D
		_spin.append(hub)
		var disc := MeshInstance3D.new()      # размытый диск винта
		var cm := CylinderMesh.new()
		cm.top_radius = prop_r
		cm.bottom_radius = prop_r
		cm.height = 0.05
		disc.mesh = cm
		disc.rotation = Vector3(PI / 2, 0, 0)
		disc.material_override = _flat(Color(0.92, 0.9, 0.85, 0.22))
		disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		hub.add_child(disc)
	return p


func _spawn_planes() -> void:
	_plane("spitfire", Vector3(4, ALT + 6, 66), Vector3(0, 0, -0.12), 6.0)
	var pos := [[-74, -62, 0.25], [-22, -82, -0.1], [34, -96, 0.0], [88, -70, -0.25], [-40, -18, 0.35]]
	for i in pos.size():
		var e: Array = pos[i]
		_plane("bf109", Vector3(e[0], ALT + 10 + i * 2, e[1]), Vector3(0.12, PI, e[2]), 5.0)


# ---------------------------------------------------------------- эффекты
func _glow(c: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.emission_enabled = true
	m.emission = c
	m.emission_energy_multiplier = energy
	return m


func _flat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = c
	return m


func _box(size: float, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3.ONE * size
	mi.mesh = bm
	mi.material_override = mat
	return mi


func _spawn_effects(world: Node3D) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	# пули игрока: парные трассеры
	var tracer := CapsuleMesh.new()
	tracer.radius = 0.7
	tracer.height = 7.4
	for k in 4:
		for sx in [-5.0, 5.0]:
			var b := MeshInstance3D.new()
			b.mesh = tracer
			b.material_override = _glow(Color(1.0, 0.88, 0.44), 4.0)
			b.rotation = Vector3(PI / 2, 0, 0)
			b.position = Vector3(4 + sx, ALT + 6, 40 - k * 24)
			add_child(b)
			_bullets.append([b, Vector3(0, 0, -160), b.position])
	# вражеские пули: светящиеся шарики веером
	var orb := SphereMesh.new()
	orb.radius = 1.5
	orb.height = 3.0
	var foes := [Vector3(-74, ALT + 10, -62), Vector3(-22, ALT + 12, -82), Vector3(34, ALT + 14, -96),
		Vector3(88, ALT + 16, -70)]
	for f in foes:
		for k in 4:
			for a in [-0.35, 0.0, 0.35]:
				if rng.randf() < 0.35:
					continue
				var d: float = 12.0 + k * 15.0
				var b := MeshInstance3D.new()
				b.mesh = orb
				b.material_override = _glow(Color(1.0, 0.54, 0.19), 3.5)
				var dir := Vector3(sin(a), 0, cos(a))
				b.position = f + dir * d + Vector3(0, -2, 0)
				add_child(b)
				_bullets.append([b, dir * 60.0, f + dir * 12.0 + Vector3(0, -2, 0)])
	# взрыв из кубов: горячее ядро, оранжевая оболочка, тёмные обломки
	_explosion = Node3D.new()
	_explosion.position = Vector3(44, ALT + 14, -48)
	add_child(_explosion)
	for i in 70:
		var d := pow(rng.randf(), 0.6) * 13.0
		var c := Color(1.0, 0.95, 0.69) if d < 6 else (Color(1.0, 0.63, 0.19) if d < 10 else Color(0.88, 0.35, 0.09))
		var cube := _box(rng.randf_range(1.6, 4.2), _glow(c, 4.0 if d < 6 else 2.5))
		cube.position = Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.6, 1), rng.randf_range(-1, 1)).normalized() * d
		cube.rotation = Vector3(rng.randf() * 3, rng.randf() * 3, rng.randf() * 3)
		_explosion.add_child(cube)
	for i in 26:
		var cube := _box(rng.randf_range(1.2, 3.0), _glow(Color(0.16, 0.15, 0.13), 0.0))
		cube.position = Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.2, 1), rng.randf_range(-1, 1)).normalized() \
			* rng.randf_range(14, 30)
		_explosion.add_child(cube)
	# вспышки зениток
	for n in world.find_children("flak38*", "", true, false):
		var fl := MeshInstance3D.new()
		var sm := SphereMesh.new()
		sm.radius = 2.2
		sm.height = 4.4
		fl.mesh = sm
		fl.material_override = _glow(Color(1.0, 0.82, 0.44), 5.0)
		fl.position = (n as Node3D).position + Vector3(0, 9, -6)
		add_child(fl)
	# монета и ящик «P»
	var coin := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 5.0
	cyl.bottom_radius = 5.0
	cyl.height = 1.6
	coin.mesh = cyl
	var gold := StandardMaterial3D.new()
	gold.albedo_color = Color(0.95, 0.75, 0.19)
	gold.metallic = 0.6
	gold.roughness = 0.35
	coin.material_override = gold
	coin.position = Vector3(-52, ALT + 4, -4)
	coin.rotation = Vector3(1.2, 0, 0.3)
	add_child(coin)
	_spin.append(coin)
	var crate := _box(9.0, _glow(Color(0.69, 0.44, 0.16), 0.3))
	crate.position = Vector3(48, ALT + 2, 8)
	crate.rotation = Vector3(0.3, 0.6, 0)
	add_child(crate)
	var label := Label3D.new()
	label.text = "P"
	label.font_size = 96
	label.pixel_size = 0.07
	label.modulate = Color(1.0, 0.9, 0.63)
	label.outline_size = 12
	label.position = Vector3(0, 4.6, 0)
	label.rotation = Vector3(-PI / 2, 0, 0)
	crate.add_child(label)
	# воксельные облака выше самолётов (отбрасывают тени)
	var cloud_mat := StandardMaterial3D.new()
	cloud_mat.albedo_color = Color(1, 1, 1, 0.9)
	cloud_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	cloud_mat.roughness = 1.0
	for c in [[-112.0, -110.0, 16], [126.0, -126.0, 14], [-120.0, 70.0, 12]]:
		var g := Node3D.new()
		g.position = Vector3(c[0], ALT + 46, c[1])
		add_child(g)
		for i in c[2]:
			var s := rng.randf_range(6, 11)
			var part := _box(1.0, cloud_mat)
			part.scale = Vector3(s, s * 0.7, s)
			part.position = Vector3(rng.randf_range(-16, 16), rng.randf_range(0, 6), rng.randf_range(-10, 10))
			g.add_child(part)


func _process(delta: float) -> void:
	_t += delta
	for n in _spin:
		if String(n.name).begins_with("Prop"):
			n.rotate_object_local(Vector3.FORWARD, delta * 40.0)
		else:
			n.rotate_y(delta * 2.0)
	for b in _bullets:
		var node: Node3D = b[0]
		node.position += b[1] * delta
		if node.position.distance_to(b[2]) > 110.0:
			node.position = b[2]
	if _explosion:
		var k := fmod(_t, 1.6) / 1.6
		_explosion.scale = Vector3.ONE * (0.6 + k * 0.8)
