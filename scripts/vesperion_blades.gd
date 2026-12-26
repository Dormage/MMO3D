extends SkeletonModifier3D
## Last modifier on the rig. The grips follow the real palms including any
## recoil, while the ribbons sample the same stroke at earlier phases.
const HUES := ["bc58ff","49dfff","ff4a96","577aff","ffac32","28ffc1"]
const STEPS := 10
var arms: Array[int] = []
var elbows: Array[int] = []
var palms: Array[int] = []
var grips := PackedVector3Array()
var blades := MultiMesh.new()
var trails := ImmediateMesh.new()
var silk := StandardMaterial3D.new()
var beat := 0.
var recovery := 0.
var holder: Node3D

func setup(parent: Node3D) -> void:
	holder = parent
	var rig := get_skeleton()
	for tier in 3:
		for side in [-1,1]:
			var tag := str(side)+"_"+str(tier)
			arms.append(rig.find_bone("Arm"+tag))
			elbows.append(rig.find_bone("Elbow"+tag))
			palms.append(rig.find_bone("Palm"+tag))
	grips.resize(6)
	blades.mesh = _sword()
	blades.transform_format = MultiMesh.TRANSFORM_3D
	blades.use_custom_data = true
	blades.instance_count = 6
	blades.visible_instance_count = 0
	blades.custom_aabb = AABB(Vector3(-8,-2,-8),Vector3(16,16,16))
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = blades
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(batch)
	silk.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	silk.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	silk.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	silk.cull_mode = BaseMaterial3D.CULL_DISABLED
	silk.vertex_color_use_as_albedo = true
	var ribbons := MeshInstance3D.new()
	ribbons.mesh = trails
	ribbons.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(ribbons)
	cancel()

func _sword() -> ArrayMesh:
	# The hilt straddles the origin. UV.x distinguishes gilding, gem, and edge.
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var up := Vector3.UP
	var gold := Color("f6ae45")
	art.shaft(-up*.46,up*.36,.058,.06,Color("3b193b"))
	for y in [-.42,-.22,.21,.31]:
		art.shaft(up*y,up*(y+.047),.093,.093,gold)
	art.shaft(-up*.56,-up*.42,.015,.11,Color.WHITE,1.,4)
	for side: float in [-1.,1.]:
		var shoulder := up*.47+Vector3.RIGHT*side*.24
		var point := up*.76+Vector3.RIGHT*side*.37
		art.shaft(up*.34,shoulder,.118,.074,gold)
		art.shaft(shoulder,point,.074,0.,gold)
		art.shaft(shoulder,point-Vector3.RIGHT*side*.11,.044,0.,Color.WHITE,1.)
		# Four bevels on each side of the central ridge.
		for face: float in [-1.,1.]:
			var a := up*.37
			var b := up*.85+Vector3.RIGHT*side*.189
			var c := up*2.35+Vector3.RIGHT*side*.105
			var tip := up*2.97
			var ridge := up*.86+Vector3.BACK*face*.114
			var high := up*2.28+Vector3.BACK*face*.062
			art.tri(a,b,ridge,Color.WHITE,1.)
			art.quad(ridge,b,c,high,Color.WHITE,1.)
			art.tri(high,c,tip,Color.WHITE,1.)
			art.shaft(b,c,.017,.013,Color.WHITE,2.,4)
			art.shaft(c,tip,.013,0.,Color.WHITE,2.,4)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/vesperion_blade.gdshader")
	art.st.set_material(mat)
	art.st.index()
	return art.st.commit()

func cancel() -> void:
	active = false
	blades.visible_instance_count = 0
	trails.clear_surfaces()

func conduct(p: float, r: float) -> void:
	beat = p+r*.31
	recovery = r
	active = true

func _rotate(index: int, angles: Vector3) -> void:
	var rig := get_skeleton()
	var pose := rig.get_bone_global_pose(index)
	pose.basis = Basis.from_euler(angles)*pose.basis
	rig.set_bone_global_pose(index,pose)

func _stroke(tier: int, phase: float) -> float:
	var end := 1.-.113*tier
	return pow(smoothstep(end-.235,end,phase),2.1)

func _axis(side: float, tier: int, cut: float) -> Vector3:
	# Low pair scoops up, middle pair crosses, crown pair cleaves down.
	var angle := lerpf(1.47,-.81,cut)
	var elevation := lerpf(.76-.68*tier,-.96+.61*tier,cut)
	return Vector3(side*sin(angle)*cos(elevation),sin(elevation),cos(angle)*cos(elevation))

func _process_modification_with_delta(_delta: float) -> void:
	var rig := get_skeleton()
	var relax := 1.-smoothstep(.2,.94,recovery)
	var charge := smoothstep(.06,.68,beat)*relax
	_rotate(rig.find_bone("Root"),Vector3(0.,.22*charge*sin(beat*TAU),0.))
	var local := holder.global_transform.affine_inverse()*rig.global_transform
	trails.clear_surfaces()
	for i in 6:
		var tier := i >> 1
		var side := -1. if i%2==0 else 1.
		var size := smoothstep(.045+.12*tier,.28+.12*tier,beat)*(1.-smoothstep(.17,.72,recovery))
		var cut := _stroke(tier,beat)
		var wind := charge*(1.-cut)
		_rotate(arms[i],Vector3(-.2*wind,side*(.4*wind-.65*cut*relax),side*.16*wind))
		_rotate(elbows[i],Vector3(.32*cut*relax,-side*.27*cut*relax,side*(tier-1)*.38*cut*relax))
		_rotate(palms[i],Vector3((1-tier)*(.62*cut-.28)*charge,-side*.52*cut*relax,0.))
		var grip := local*rig.get_bone_global_pose(palms[i])*Vector3(side*.12,.149-tier*.143,.244)
		grips[i] = grip
		var axis := _axis(side,tier,cut)
		var width := axis.cross(Vector3.UP).normalized().rotated(axis,side*1.03)
		var basis := Basis(width,axis,width.cross(axis))
		var hue := Color(HUES[i])
		blades.set_instance_custom_data(i,Color(hue,beat))
		blades.set_instance_transform(i,Transform3D(basis.scaled(Vector3.ONE*maxf(.001,size)),grip))
		if cut<=.001 or _stroke(tier,beat-.086)>=.999:
			continue
		# Each sword gets its own strip. Joining strips would draw a
		# triangle across the boss between successive hands.
		trails.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP,silk)
		for j in STEPS+1:
			var f := float(j)/STEPS
			var dir := _axis(side,tier,_stroke(tier,beat-.086*f))
			trails.surface_set_color(Color(hue,0.))
			trails.surface_add_vertex(grip+dir*.42)
			trails.surface_set_color(Color(hue,.56*(1.-f)))
			trails.surface_add_vertex(grip+dir*(2.88-.56*f))
		trails.surface_end()
	blades.visible_instance_count = 6
