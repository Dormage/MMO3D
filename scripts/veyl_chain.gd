extends MultiMeshInstance3D
## The persistent Blood Contract shares its link geometry with Veyl's casts.
var holder: Node3D
var remaining := 1.
var rig: Skeleton3D
var clasp: int

func _ready() -> void:
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	multimesh = links(48)
	rig = get_parent()._model.find_children("*","Skeleton3D",true,false)[0]
	clasp = rig.find_bone("Watch")

static func links(count:int) -> MultiMesh:
	var link := TorusMesh.new()
	link.inner_radius = .57
	link.outer_radius = 1.
	link.rings = 10
	link.ring_segments = 4
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	mat.albedo_color = Color(1.38,1.38,1.38)
	link.material = mat
	var batch := MultiMesh.new()
	batch.mesh = link
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_colors = true
	batch.instance_count = count
	return batch

static func strand(batch:MultiMesh,offset:int,count:int,a:Vector3,b:Vector3,bow:Vector3,
		width:float,phase:float,tint:Color,flare:Color) -> void:
	var step := (b-a)/count
	for i in count:
		var u := (i+.5)/count
		var point := a.lerp(b,u)+bow*sin(u*PI)
		var axis := step+bow*PI*cos(u*PI)/count
		if axis.is_zero_approx():
			axis = Vector3.FORWARD*.001
		var basis := Basis.looking_at(axis,Vector3.RIGHT if absf(axis.normalized().y)>.98 else Vector3.UP)
		basis *= Basis(Vector3.BACK,PI*.5*(i%2)+.4)
		var flash := pow(maxf(0.,cos(TAU*(u-phase))),5.)
		batch.set_instance_color(offset+i,tint.lerp(flare,flash))
		batch.set_instance_transform(offset+i,Transform3D(basis.scaled_local(Vector3(width,width,axis.length()*.72)),point))

func _process(_delta:float) -> void:
	if not is_instance_valid(holder):
		hide()
		set_process(false)
		return
	global_position = rig.to_global(rig.get_bone_global_pose(clasp).origin)
	var end := holder.global_position+Vector3.UP-global_position
	var count := clampi(ceili(end.length()*3.),5,48)
	multimesh.visible_instance_count = count
	# Blood flows from the debtor back into the ticking watch.
	var tension := 1.-smoothstep(.0,.45,remaining)
	strand(multimesh,0,count,Vector3.ZERO,end,Vector3.DOWN*(.58-.47*tension),
		.113+.043*tension,remaining*9.,Color("ff1642"),Color("ffdd98"))
