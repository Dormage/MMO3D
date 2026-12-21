extends RefCounted

const Crossings := preload("res://scripts/island_crossings.gd")
const FIELDS := preload("res://assets/worlds/island/meadow.png")

static func stream() -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.resource_name = "Water_Runtime"
	mat.shader = preload("res://shaders/island_stream.gdshader")
	mat.set_shader_parameter("field",FIELDS)
	return mat

static func _meadow() -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.resource_name = "Island_Loam"
	mat.shader = preload("res://shaders/island_meadow.gdshader")
	mat.set_shader_parameter("fields",FIELDS)
	mat.set_shader_parameter("turf",preload("res://assets/worlds/island/textures/grass.png"))
	mat.set_shader_parameter("dust",preload("res://assets/worlds/island/textures/tile_dirt.png"))
	return mat

static func _near_span(p: Vector3) -> bool:
	for span in Crossings.SPANS:
		var along: Vector3 = span[1]
		var offset: Vector3 = p-span[0]
		var z := offset.dot(along)
		if z > -0.5 and z < span[2]+0.5 and absf(offset.dot(Vector3.UP.cross(along))) < 1.94:
			return true
	return false

# Centres of flooded shrub clusters and the obstructed spawn in the source GLB.
const CLEARINGS := [Vector2.ZERO,Vector2(24,-2),Vector2(25,1),Vector2(29,-3),Vector2(-33,31),Vector2(-12.1,31.2),Vector2(-9.4,22.8),
	Vector2(-2.2,28.5),Vector2(-25,19.2),Vector2(-25.2,15.2),Vector2(-9.4,4.8),
	Vector2(-8.7,33.6),Vector2(-41.8,14.2),Vector2(-18.9,-0.9),Vector2(-31.1,14.8)]

static func _in_clearing(mid: Vector3) -> bool:
	var pos := Vector2(mid.x,mid.z)
	for center in CLEARINGS:
		if pos.distance_squared_to(center) < 5.76:
			return true
	return false

static func _clear_channel(a: Array, xf: Transform3D, shrub := false) -> void:
	var positions: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var old: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var kept := PackedInt32Array()
	for i in range(0,old.size(),3):
		var mid := xf*((positions[old[i]]+positions[old[i+1]]+positions[old[i+2]])/3.0)
		if not (absf(mid.x+35)<2.1 and mid.z < -18 and mid.z > -27) and not _near_span(mid) and not (shrub and _in_clearing(mid)):
			kept.append(old[i])
			kept.append(old[i+1])
			kept.append(old[i+2])
	a[Mesh.ARRAY_INDEX] = kept

# Grade the northwest ascent on the actual terrain before generating collision.
# Blend into the existing plateau beyond the trail shoulders.
static func _grade(a: Array, xf: Transform3D) -> void:
	var vs: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var inv := xf.affine_inverse()
	for i in vs.size():
		var p := xf*vs[i]
		# Match the two six-tread runs and the diagonal garden roads.
		# Each grade feeds rendering, collision and the navigation bake.
		if p.x>14 and p.x<45 and p.z>10 and p.z<45:
			var grade := 0.0
			var weight_x := 0.0
			var normal_x := Vector3.UP
			if p.z < 21:
				weight_x = 1.0-smoothstep(1.55,3.0,absf(p.x-26.26))
				grade = (p.z-14.15)/3.65
				normal_x = Vector3(0,1,-2./3.65)
			elif p.z > 28:
				if p.x > 30:
					grade = (41.-p.z-.35*(p.x-37.))/5.
					weight_x = 1.-smoothstep(2.4,4.,absf(p.x-p.z+1.5))
					normal_x = Vector3(.14,1,.4)
				elif p.x < 23.8:
					grade = (p.x-17.5)/5.
					weight_x = 1.-smoothstep(1.9,3.6,absf(p.z-p.x-13.))
					normal_x = Vector3(-.4,1,0)
				else:
					grade = (39.75-p.z)/3.7
					weight_x = 1.-smoothstep(1.45,2.7,absf(p.x-25.5))
					normal_x = Vector3(0,1,2./3.7)
			if weight_x>0:
				p.y = lerpf(p.y,2.*clampf(grade,0,1),weight_x)
				vs[i] = inv*p
				if grade<=0 or grade>=1:
					normal_x = Vector3.UP
				normals[i] = normals[i].lerp((xf.basis.transposed()*normal_x).normalized(),weight_x).normalized()
			continue
		if absf(p.x-21.0)<4.0 and p.z<=-19 and p.z>=-28:
			var sign_z := -1.0
			var run := -p.z-20
			var slope := clampf(run/7.0,0,1)
			var blend := 1.0-smoothstep(1.9,4.0,absf(p.x-21.0))
			p.y = lerpf(p.y,2.0*slope,blend)
			vs[i] = inv*p
			var up := Vector3(0,1,-sign_z*2.0/7) if slope>0 and slope<1 else Vector3.UP
			normals[i] = normals[i].lerp((xf.basis.transposed()*up).normalized(),blend).normalized()
			continue
		if p.z > -18.5 or p.z < -29.0 or absf(p.x+35.0)>3.8:
			continue
		var weight := 1.0-smoothstep(1.75,3.8,absf(p.x+35.0))
		var ramp := clampf((-p.z-19.0)/8.5,0,1)
		p.y = lerpf(p.y,4.0*ramp,weight)
		vs[i] = inv*p
		var normal := Vector3(0,1,4.0/8.5) if ramp>0 and ramp<1 else Vector3.UP
		normals[i] = normals[i].lerp((xf.basis.transposed()*normal).normalized(),weight).normalized()
	a[Mesh.ARRAY_VERTEX] = vs
	a[Mesh.ARRAY_NORMAL] = normals

static func condition(root: Node3D) -> void:
	var lawn := _meadow()
	# Move complete trunk and canopy pairs. Moving only the leaves with the
	# wind shader sheared trees across the northwest bridge.
	for mi: MeshInstance3D in root.find_children("*","MeshInstance3D",true,false):
		if mi.name == &"PinesLoam":
			mi.material_override = lawn
			continue
		if mi.name == &"PinesBrook":
			mi.material_override = stream()
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		if mi.name == &"PineWalls" or String(mi.name).begins_with("Grove_"):
			var pigment := StandardMaterial3D.new()
			pigment.vertex_color_use_as_albedo = true
			pigment.cull_mode = BaseMaterial3D.CULL_DISABLED
			pigment.roughness = .92
			mi.material_override = pigment
			continue
		if mi.name not in [&"SM_Town_Ground",&"SM_Town_Rampart",&"SM_Town_Props",&"SM_Town_Buildings",&"SM_Town_Vegetation"]:
			continue
		var mesh := ArrayMesh.new()
		for s in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(s)
			var key := mat.resource_name.to_lower() if mat else ""
			# The old foam and ribbon paths include vertical sides and buried
			# floor faces. Their replacements follow the surface continuously.
			# Retire the old perimeter skirt and tilted fence rails, but
			# keep the dark lamp posts beside the doors.
			if key.begins_with("m_palisade_log.") or key.begins_with("m_base_grass.") or key.begins_with("m_bedrock."):
				continue
			if mi.name == &"SM_Town_Ground" and key.begins_with("m_soil."):
				continue
			if "bridge_" in key or "path_dirt" in key or "m_foam" in key:
				continue
			var a := mi.mesh.surface_get_arrays(s)
			# The south landing was a 34 cm high block across the top tread.
			if mi.name == &"SM_Town_Props" and key.begins_with("m_prop_stone."):
				var slab: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
				var local := mi.global_transform.affine_inverse()
				for j in slab.size():
					var world := mi.global_transform*slab[j]
					if absf(world.x-25.5)<1.8 and absf(world.z-35.24)<.86:
						world.y -= .32
						slab[j] = local*world
				a[Mesh.ARRAY_VERTEX] = slab
			if "m_crystal." in key:
				mat = ShaderMaterial.new()
				mat.resource_name = "SkyCrystal"
				mat.shader = preload("res://shaders/island_crystal.gdshader")
				var points: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
				for i in points.size():
					points[i] += mi.global_basis.inverse() * Vector3.UP * 3.8
				a[Mesh.ARRAY_VERTEX] = points
			# The first 19 vegetation surfaces are shrubs, blooms and fungi.
			if mi.name == &"SM_Town_Vegetation" and s < 19:
				_clear_channel(a,mi.global_transform,true)
				if a[Mesh.ARRAY_INDEX].is_empty():
					continue
			if "m_bark." in key or "pine_needles" in key or "foliage_lime" in key:
				var vs: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
				var xf := mi.global_transform
				var inv := xf.affine_inverse()
				for index in vs.size():
					var p := xf*vs[index]
					if mi.name == &"SM_Town_Props":
						if p.distance_squared_to(Vector3(-36.7,2.5,-4.4)) < 14.0:
							p += Vector3(6,0,2)
						elif p.distance_squared_to(Vector3(-30.8,2.5,-15.8)) < 14.0:
							p += Vector3(1,0,3)
					elif p.x > -8 and p.x < 2 and p.z > -7 and p.z < 4:
						p += Vector3(-3.3,-0.52,-2.5)
					vs[index] = inv*p
				a[Mesh.ARRAY_VERTEX] = vs
			if "m_ground." in key or "island_grass" in key:
				_grade(a,mi.global_transform)
				mat = lawn
			elif "prop_stone" in key or "prop_moss" in key or "reed" in key or "cattail" in key or "palisade" in key:
				_clear_channel(a,mi.global_transform)
				if a[Mesh.ARRAY_INDEX].is_empty():
					continue
			if ("timber" in key or "palisade" in key or "shutter" in key or "barrel_wood" in key or "house_planks" in key) and mat is StandardMaterial3D:
				mat = mat.duplicate()
				mat.albedo_color = Color("603523") if "dark" in key else Color("996344")
				mat.albedo_texture = preload("res://assets/worlds/island/textures/tile_wood.png")
			if ("stone" in key or "rubble" in key) and mat is StandardMaterial3D:
				mat = mat.duplicate()
				mat.albedo_texture = preload("res://assets/worlds/island/textures/rock_granite.png")
				mat.albedo_color = Color("7a869d") if "dark" in key else Color("adb1bc")
				mat.uv1_triplanar = true
				mat.uv1_world_triplanar = true
				mat.uv1_scale = Vector3.ONE*0.68
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a)
			mesh.surface_set_material(mesh.get_surface_count()-1,mat)
		mi.mesh = mesh
	Crossings.new().build(root)
	preload("res://scripts/island_rim.gd").new().build(root)

static func tint(m: ShaderMaterial, key: String) -> void:
	var color := Color.WHITE
	if "pine_needle" in key:
		color = Color("41765b")
	elif "fern" in key:
		color = Color("69a061")
	elif "cattail" in key:
		color = Color("b47440")
	elif "reed" in key or "grass_blade" in key:
		color = Color("85a65c")
	elif "petal_center" in key:
		color = Color("ffbf43")
	elif "petal" in key:
		color = Color("a29adc") if "purple" in key else Color("ffdba1")
	elif "foliage" in key or "bush_bloom" in key:
		m.set_shader_parameter("island_leaves",true)
	if color != Color.WHITE:
		m.set_shader_parameter("tint",color)
		m.set_shader_parameter("use_vertex_color",false)
		m.set_shader_parameter("use_texture",false)
