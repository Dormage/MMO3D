extends RefCounted
const FIELD := preload("res://assets/worlds/wetlands/marsh.png")
const Spans := preload("res://scripts/wetland_spans.gd")

static func water() -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.resource_name = "Water_Runtime"
	mat.shader = preload("res://shaders/marsh_water.gdshader")
	mat.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	return mat

static func condition(root: Node3D, map: Node3D) -> void:
	var land: MeshInstance3D = root.find_child("SM_Ground",true,false)
	var a := land.mesh.surface_get_arrays(0)
	var vs: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var index: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	# The final 2,118 road triangles were floating or buried. Their shape is
	# preserved in FIELD and painted on the terrain itself.
	if vs.size()==221011 and index.size()==433135*3:
		index = index.slice(0,index.size()-2118*3)
		a[Mesh.ARRAY_INDEX]=index
	var ground := ArrayMesh.new()
	ground.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/marsh_ground.gdshader")
	mat.set_shader_parameter("field",FIELD)
	mat.set_shader_parameter("detail",preload("res://assets/worlds/wetlands/textures/terrain_detail.png"))
	ground.surface_set_material(0,mat)
	land.mesh = ground
	_shore(map,vs,index)
	for key in ["SM_Vegetation","SM_EyeFlower","SM_Bridges","SM_Props","SM_Sluice","SM_RibCourt"]:
		var mi: MeshInstance3D = root.find_child(key,true,false)
		var paint := ShaderMaterial.new()
		paint.shader = preload("res://shaders/marsh_color.gdshader")
		paint.set_shader_parameter("leaves",key=="SM_Vegetation")
		paint.set_shader_parameter("wood",key=="SM_Bridges" or key=="SM_Sluice")
		paint.set_shader_parameter("detail",preload("res://assets/worlds/wetlands/textures/terrain_detail.png"))
		paint.resource_name = mi.mesh.surface_get_material(0).resource_name
		mi.mesh.surface_set_material(0,paint)
		if key in ["SM_Vegetation","SM_RibCourt"]:
			var surfaces: Array[int]=[0]
			preload("res://scripts/island_ground_cover.gd").bake(mi,surfaces,false,true)
	# The extension replaces the entire water sheet. Retain the measured mask.
	var old := root.find_child("SM_Water",true,false)
	map._others.erase(old)
	old.free()

# Extract the actual shoreline at the waterline instead of surrounding the
# rectangular water plane. Leave openings for decks and their approach ramps.
static func _shore(map: Node3D,vs: PackedVector3Array,idx: PackedInt32Array) -> void:
	var wall := PackedVector3Array()
	var mask := PackedByteArray()
	mask.resize(163*163)
	for i in range(0,idx.size(),3):
		var a := vs[idx[i]]
		var b := vs[idx[i+1]]
		var c := vs[idx[i+2]]
		if minf(a.y,minf(b.y,c.y))>0.065:
			continue
		var m := (a+b+c)/3
		var x := roundi(m.x+81.5)
		var z := roundi(m.z+81.5)
		if m.y<=0.04 and x>=0 and x<163 and z>=0 and z<163:
			mask[z*163+x]=1
		if maxf(a.y,maxf(b.y,c.y))<=0.065 or Spans.on_span(m,2.4):
			continue
		var points := PackedVector3Array()
		for pair in [[a,b],[b,c],[c,a]]:
			var u: Vector3 = pair[0]
			var v: Vector3 = pair[1]
			if (u.y>0.065)!=(v.y>0.065):
				points.append(u.lerp(v,(0.065-u.y)/(v.y-u.y)))
		if points.size()==2:
			var p := points[0]-Vector3.UP*0.25
			var q := points[1]-Vector3.UP*0.25
			var h := Vector3.UP*1.6
			wall.append_array([p,q,p+h,q,q+h,p+h])
	map._water_cells=mask
	map._make_body(wall,"WaterBarrier",map.layer_solid)
	map.get_node("WaterBarrier").get_child(0).shape.backface_collision=true
	print("MARSH_SHORE edges=",wall.size()/6)

