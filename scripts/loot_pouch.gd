extends RefCounted
## A gathered, fluted purse. Build the lathed mesh once and share it across drops.
const SEGMENTS := 30
# Height, radius, depth of folds and gold trim mask, from base to gathered mouth.
const PROFILE := [
	Vector4(0.01,0.02,0,0), Vector4(0.025,0.21,0.01,0),
	Vector4(0.09,0.29,0.018,0), Vector4(0.20,0.32,0.021,0),
	Vector4(0.31,0.27,0.023,0), Vector4(0.44,0.145,0.024,0),
	Vector4(0.44,0.17,0.003,1), Vector4(0.47,0.18,0.003,1),
	Vector4(0.50,0.163,0.003,1), Vector4(0.50,0.14,0.025,0),
	Vector4(0.60,0.205,0.036,0), Vector4(0.61,0.21,0.036,1),
	Vector4(0.63,0.212,0.036,1), Vector4(0.63,0.17,0.036,1),
	Vector4(0.55,0.12,0.012,0), Vector4(0.54,0.001,0,0)
]
static var purse: ArrayMesh

static func _build() -> ArrayMesh:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for row in PROFILE.size():
		var band: Vector4 = PROFILE[row]
		for i in SEGMENTS+1:
			var u := float(i)/SEGMENTS
			var a := u*TAU
			var r := band.y + band.z*cos(10.*a)
			var y := band.x + (0.032*sin(5.*a) if row >= 10 else 0.)
			surface.set_uv(Vector2(u,y))
			surface.set_color(Color(band.w,0,0))
			surface.add_vertex(Vector3(r*cos(a),y,r*sin(a)))
			if i and row:
				var k := row*(SEGMENTS+1)+i
				var j := k-SEGMENTS-1
				for idx in [j-1,j,k,k,k-1,j-1]:
					surface.add_index(idx)
	surface.generate_normals()
	return surface.commit()


static func attach(root: Node3D, color: Color) -> void:
	if purse == null:
		purse = _build()
	var bag := MeshInstance3D.new()
	bag.name = "Pouch"
	bag.mesh = purse
	var satin := ShaderMaterial.new()
	satin.shader = preload("res://shaders/loot_pouch.gdshader")
	satin.set_shader_parameter("tint",color)
	bag.material_override = satin
	root.add_child(bag)
	var halo := MeshInstance3D.new()
	var disc := PlaneMesh.new()
	disc.size = Vector2.ONE*1.54
	var aura := ShaderMaterial.new()
	aura.shader = preload("res://shaders/loot_halo.gdshader")
	aura.set_shader_parameter("tint",color)
	disc.material = aura
	halo.mesh = disc
	halo.position.y = 0.058
	halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(halo)
	var stars := CPUParticles3D.new()
	stars.amount = 7
	stars.lifetime = 1.15
	stars.position.y = 0.28
	stars.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE_SURFACE
	stars.emission_sphere_radius = 0.36
	stars.local_coords = true
	stars.gravity = Vector3.UP*0.72
	stars.scale_amount_min = 0.45
	stars.scale_amount_max = 1.1
	stars.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	stars.mesh = preload("res://scripts/weapon_aura.gd")._mote(color.lightened(.42),true,.34,1.)
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color.TRANSPARENT,Color.WHITE,Color.TRANSPARENT])
	stars.color_ramp = fade
	root.add_child(stars)
