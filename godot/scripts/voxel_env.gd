class_name VoxelEnv
## Общие настройки воксельного вида: окружение и солнце по времени суток,
## материал с цветом из вершин для моделей «печи» (tools/voxel).

## Время суток миссии (campaign_data: time) → свет. Направление — откуда светит солнце.
const TOD := {
	"day": {"sun": Color(1.0, 0.89, 0.74), "energy": 1.7, "ambient": Color(0.8, 0.86, 1.0), "amb_e": 0.6,
		"sky": Color(0.62, 0.72, 0.78), "dir": Vector3(-140, 220, 90)},
	"dawn": {"sun": Color(1.0, 0.78, 0.56), "energy": 1.5, "ambient": Color(0.85, 0.8, 0.92), "amb_e": 0.55,
		"sky": Color(0.78, 0.74, 0.8), "dir": Vector3(-200, 150, -60)},
	"sunset": {"sun": Color(1.0, 0.66, 0.4), "energy": 1.45, "ambient": Color(0.88, 0.76, 0.78), "amb_e": 0.5,
		"sky": Color(0.82, 0.68, 0.64), "dir": Vector3(210, 140, -40)},
	"night": {"sun": Color(0.62, 0.7, 1.0), "energy": 0.5, "ambient": Color(0.25, 0.3, 0.48), "amb_e": 0.45,
		"sky": Color(0.12, 0.15, 0.24), "dir": Vector3(-80, 200, 60)},
}


static func preset(time_of_day: String) -> Dictionary:
	return TOD.get(time_of_day, TOD["day"])


static func make_environment(time_of_day: String) -> WorldEnvironment:
	var p := preset(time_of_day)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = p["sky"]
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = p["ambient"]
	env.ambient_light_energy = p["amb_e"]
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.05
	env.glow_enabled = true            # светятся только эмиссивные материалы: пули, вспышки, взрывы
	env.glow_intensity = 0.8
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.1
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.2
	env.adjustment_contrast = 1.05
	var we := WorldEnvironment.new()
	we.environment = env
	return we


## Солнце добавляется в parent (look_at требует, чтобы узел был в дереве).
static func add_sun(parent: Node, time_of_day: String) -> DirectionalLight3D:
	var p := preset(time_of_day)
	var sun := DirectionalLight3D.new()
	sun.light_color = p["sun"]
	sun.light_energy = p["energy"]
	sun.shadow_enabled = true
	sun.shadow_blur = 1.5
	# один каскад и дальность по кадру: каждый каскад заново рисует всю геометрию теней
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun.directional_shadow_max_distance = 480.0
	parent.add_child(sun)
	sun.look_at_from_position(p["dir"], Vector3.ZERO)
	return sun


static func vertex_material(kind := "voxel") -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.9
	if kind == "voxel_water":
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color = Color(1, 1, 1, 0.8)
		m.roughness = 0.25
	elif kind == "voxel_glass":
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color = Color(1, 1, 1, 0.75)
		m.roughness = 0.15
		m.metallic = 0.2
	elif kind == "voxel_emissive":
		m.emission_enabled = true
		m.emission_energy_multiplier = 2.0
	return m


## Цвет вокселей хранится в вершинах — включаем его во всех мешах, импортированных из glb.
static var _cache := {}


static func prepare(root: Node, cast_shadows := true) -> void:
	var cache := _cache
	for n in root.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if cast_shadows \
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for i in mi.mesh.get_surface_count():
			var src := mi.get_active_material(i)
			var kind: String = src.resource_name if src else "voxel"
			if not cache.has(kind):
				cache[kind] = vertex_material(kind)
			mi.set_surface_override_material(i, cache[kind])
			if kind == "voxel_water":
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## Первый меш модели из glb (для MultiMesh).
static func first_mesh(scene: PackedScene) -> Mesh:
	var root := scene.instantiate()
	var found: Mesh = null
	for n in root.find_children("*", "MeshInstance3D", true, false):
		found = (n as MeshInstance3D).mesh
		break
	root.free()
	return found
