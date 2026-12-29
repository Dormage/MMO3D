extends "res://scripts/workshop_mesh.gd"

const STONE := ["664b47","846056","563f40","9b7061"]
const BRICK := ["923f29","b25332","a4482a","803724"]
const SLATE := ["384052","465269","333543","534f61"]
const AXIS := Vector3(PI/2,0,0)

func _stack(x: float, base: float, height: float, width: float, trim: String) -> void:
	var y := base+height*.5
	_piece(Vector3(x,y,-.28),Vector3(width,height,width),IRON,Vector3.ZERO,true)
	for h in [base+.06,y,base+height-.09]:
		_piece(Vector3(x,h,-.28),Vector3(width+.1,.12,width+.1),trim,Vector3.ZERO,true)
	_piece(Vector3(x,base+height,-.28),Vector3(width*.79,.01,width*.79),"201619",Vector3.ZERO,true)

## Rises from the main stack, wherever the smelter stands.
func _smoke(body: StaticBody3D, level: int) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/hearth_air.gdshader")
	mat.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	mat.set_shader_parameter("smoke",true)
	var quad := QuadMesh.new()
	quad.material = mat
	var plume := MultiMesh.new()
	plume.mesh = quad
	plume.transform_format = MultiMesh.TRANSFORM_3D
	plume.use_custom_data = true
	plume.instance_count = 7
	for i in 7:
		plume.set_instance_transform(i,Transform3D.IDENTITY)
		plume.set_instance_custom_data(i,Color(randf(),i/7.,randf(),[.86,1.09,1.14][level-1]))
	var smoke := MultiMeshInstance3D.new()
	smoke.name = "Smoke"
	smoke.multimesh = plume
	smoke.extra_cull_margin = 8.
	smoke.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	smoke.position = Vector3(0,[2.07,2.61,2.91][level-1],-.28)
	# Low quality hides this group, also for a smelter that arrives later.
	var scenery := body.get_tree().get_first_node_in_group(&"town_extra")
	smoke.visible = scenery == null or scenery.visible
	smoke.add_to_group(&"town_extra")
	body.add_child(smoke)

func build(body: StaticBody3D, level: int) -> void:
	var rich := level==3
	var width := 1.44+.45*level
	var trim := BRASS if rich else "b86c39" if level==2 else IRON
	var palette := SLATE if rich else BRICK if level==2 else STONE
	_piece(Vector3(0,.1,0),Vector3(width,.2,1.72),IRON)
	# Tapered courses of staggered firebrick.
	var rows := 6+level
	for row in rows:
		var y := .3+.2*row
		var r := .78-maxi(0,row-4)*.068
		for i in 14:
			var a := TAU*(i+.5*(row%2))/14.
			_piece(Vector3(sin(a)*r,y,cos(a)*r),Vector3(.456*r,.192,.18),palette[(i*3+row+i*row)%4],Vector3(0,a,0))
	_piece(Vector3(0,.2+rows*.2,0),Vector3(1.47-.14*level,.15,1.47-.14*level),trim,Vector3.ZERO,true)
	if level==1:
		_stack(0,1.62,.45,.61,"664d44")
	else:
		_stack(0,.22+rows*.2,.89 if rich else .79,.62,trim)
		for side in [-1,1]:
			var x: float = side*(width*.5-.22)
			_piece(Vector3(x,.84,0),Vector3(.37,1.38,.8),IRON)
			for y in [.31,1.32,1.55]:
				_piece(Vector3(x,y,0),Vector3(.44,.1,.88),trim)
			_piece(Vector3(x,1.02,.52),Vector3(.19,1.47,.19),trim,Vector3.ZERO,true)
			for y in [.39,.8,1.7]:
				_piece(Vector3(x,y,.52),Vector3(.26,.08,.26),IRON,Vector3.ZERO,true)
			_piece(Vector3(x*.77,1.75,.52),Vector3(.58,.17,.17),trim,Vector3(0,0,PI/2),true)
			if rich:
				_stack(x,1.57,1.56,.33,trim)
				_piece(Vector3(x,1.21,.65),Vector3(.42,.14,.42),BRASS,AXIS,true)
				_piece(Vector3(x,1.21,.73),Vector3(.34,.04,.34),"ffe4aa",AXIS,true)
				_piece(Vector3(x+.035*side,1.25,.76),Vector3(.027,.18,.018),"a52112",Vector3(0,0,-.7*side))
	# Recessed firebox, arch, grate and riveted lintel.
	_piece(Vector3(0,.64,.815),Vector3(1.05,.84,.16),"211524")
	for side in [-1,1]:
		for i in 3:
			_piece(Vector3(side*.52,.32+i*.217,.875),Vector3(.21,.21,.23),trim if i==0 else palette[(i+2)%4])
	for i in 11:
		var a := PI*(i+.5)/11
		_piece(Vector3(cos(a)*.52,.865+sin(a)*.52,.88),Vector3(.23,.145,.23),trim if i==5 else palette[(i+2)%4],Vector3(0,0,a))
	for i in range(-3,4):
		_piece(Vector3(i*.122,.52,1.01),Vector3(.04,.38,.04),IRON)
	_piece(Vector3(0,.35,1.02),Vector3(1.08,.085,.09),trim)
	if rich:
		_piece(Vector3(0,1.71,.69),Vector3(.47,.47,.12),BRASS,Vector3(0,0,PI/4))
		_piece(Vector3(0,1.71,.77),Vector3(.35,.35,.08),IRON,Vector3(0,0,PI/4))
		for i in [-1,0,1]:
			_piece(Vector3(i*.08,1.71,.82),Vector3(.036,.2,.04),END)
	_finish(body,Vector3.ZERO,"Kiln")
	_piece(Vector3(0,.63,.914),Vector3(.86,.61,.05),"ffffff")
	_piece(Vector3(0,.86,.92),Vector3(.85,.055,.85),"ffffff",AXIS,true)
	_piece(Vector3(0,.24,.89),Vector3(.69,.04,.39),"ffffff")
	if rich:
		for side in [-1,1]:
			for y in [.55,.68,.81]:
				_piece(Vector3(side*1.17,y,.42),Vector3(.28,.055,.04),"ffffff")
	var fire := _finish(body,Vector3.ZERO,"MoltenOre")
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/forge.gdshader")
	fire.material_override = mat
	fire.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var light := OmniLight3D.new()
	body.add_child(light)
	light.position = Vector3(0,.74,1.23)
	light.light_color = Color("ff752d")
	light.light_energy = .66
	light.omni_range = 1.6+.18*level
	light.distance_fade_enabled = true
	light.distance_fade_begin = 20
	light.distance_fade_length = 5
	var pulse := light.create_tween().set_loops()
	pulse.tween_property(light,"light_energy",1.17,.23+.04*level)
	pulse.tween_property(light,"light_energy",.66,.35)
	if RegionState.current_id() == "town":
		_smoke(body,level)
