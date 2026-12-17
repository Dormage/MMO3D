extends RefCounted
## Each workshop is batched into a static frame and independently driven wheels.
const OAK := "8e4828"
const END := "f3bd71"
const PINE := "d88742"
const DARK := "48251c"
const IRON := "394157"
const EDGE := "d4dfdc"
const BRASS := "efae45"
const JADE := "18716a"
var batch := SurfaceTool.new()
var box := BoxMesh.new()
var barrel := CylinderMesh.new()

func _init() -> void:
	barrel.radial_segments = 12
	barrel.rings = 0
	barrel.height = 1
	batch.begin(Mesh.PRIMITIVE_TRIANGLES)

func _piece(p: Vector3, size: Vector3, color: String, rot := Vector3.ZERO, round_part := false) -> void:
	var shape: PrimitiveMesh = barrel if round_part else box
	var arrays := shape.get_mesh_arrays()
	var basis := Basis.from_euler(rot)
	var tint := Color(color)
	for i in arrays[Mesh.ARRAY_INDEX]:
		batch.set_color(tint)
		batch.set_normal(basis*arrays[Mesh.ARRAY_NORMAL][i])
		batch.add_vertex(p+basis*(arrays[Mesh.ARRAY_VERTEX][i]*size))

func _finish(parent: Node3D, at: Vector3, title: String) -> MeshInstance3D:
	batch.index()
	var instance := MeshInstance3D.new()
	instance.mesh = batch.commit()
	var material := StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.roughness = .69
	instance.material_override = material
	instance.position = at
	instance.name = title
	parent.add_child(instance)
	batch.clear()
	batch.begin(Mesh.PRIMITIVE_TRIANGLES)
	return instance

