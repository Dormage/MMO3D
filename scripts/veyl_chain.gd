extends MultiMeshInstance3D
## Links in world space so the blood contract survives the end of a cast.
var holder: Node3D

func _ready() -> void:
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	multimesh = links(48,Color("ff304a"))

static func links(count:int,tint:Color) -> MultiMesh:
	var link := TorusMesh.new()
	link.inner_radius = .57
	link.outer_radius = 1.
	link.rings = 12
	link.ring_segments = 5
	var mat := StandardMaterial3D.new()
	mat.albedo_color = tint
	mat.metallic = .58
	mat.roughness = .28
	mat.emission_enabled = true
	mat.emission = tint
	mat.emission_energy_multiplier = .82
	link.material = mat
	var batch := MultiMesh.new()
	batch.mesh = link
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.instance_count = count
	return batch

static func strand(batch:MultiMesh,offset:int,count:int,a:Vector3,b:Vector3,sag:float,width:float) -> void:
	var step := (b-a)/count
	for i in count:
		var u := (i+.5)/count
		var point := a.lerp(b,u)+Vector3.DOWN*sag*sin(u*PI)
		var axis := step+Vector3.DOWN*sag*PI*cos(u*PI)/count
		var basis := Basis.looking_at(axis,Vector3.RIGHT if absf(axis.normalized().y)>.98 else Vector3.UP)
		basis *= Basis(Vector3.BACK,PI*.5*(i%2)+.4)
		batch.set_instance_transform(offset+i,Transform3D(basis.scaled_local(Vector3(width,width,axis.length()*.69)),point))

func _process(_delta:float) -> void:
	if not is_instance_valid(holder):
		hide()
		set_process(false)
		return
	global_position = get_parent().global_position+Vector3.UP*3.7
	var end := holder.global_position+Vector3.UP-global_position
	var count := clampi(ceili(end.length()*3.),5,48)
	multimesh.visible_instance_count = count
	strand(multimesh,0,count,Vector3.ZERO,end,.46,.096)
