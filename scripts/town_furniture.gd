extends RefCounted
## Low-poly shop fittings. Local +Z faces the customer.
const Goods := preload("res://scripts/town_goods.gd")
const OAK := "804324"
const PINE := "b96a31"
const DARK := "49261d"
const IRON := "394053"
const BRASS := "eba948"
const LINEN := "ffe0a2"
const WINE := "58122a"
const Cast := preload("res://scripts/townsfolk.gd")
const Civic := preload("res://scripts/civic_architecture.gd")
const OFFICERS := {
	"town": {Goods.BANKER:"aurelia", Goods.AUCTIONEER:"loren"},
	"desert": {Goods.BANKER:"nadira", Goods.AUCTIONEER:"rafiq"},
}
var materials := {}
var body: StaticBody3D

func build(parent: Node3D, id: int) -> StaticBody3D:
	var counter := id != Goods.BENCH
	body = StaticBody3D.new()
	body.name = "BlackMarketVendor" if counter else "CraftingBench"
	parent.add_child(body)
	body.collision_layer = 2
	# The trader and guide greet arrivals. Crafts share the western forge
	# lane, the bank faces the square and auctions face the east well.
	body.global_position = Vector3(-3.75,0,6.45) if counter else Vector3(-22.75,0,4.25)
	body.rotation.y = 1.15 if counter else PI/2
	if id == Goods.BANKER:
		body.name = "Banker"
		body.global_position = Vector3(-14.85,0,-.6)
		body.rotation.y = 0
	elif id == Goods.AUCTIONEER:
		body.name = "Auctioneer"
		body.global_position = Vector3(24.25,0,-1.5)
		body.rotation.y = 0
	elif id == Goods.GUIDE:
		body.name = "NewbieGuide"
		body.global_position = Vector3(-1.6,0,4.14)
		body.rotation.y = .87
	elif id == Goods.HUNTER:
		body.name = "Hunter"
		body.global_position = Vector3(-29.25,0,1.25)
		body.rotation.y = 2.0
	elif id == Goods.SMITH:
		body.name = "Blacksmith"
		body.global_position = Vector3(-22.75,0,8.75)
		body.rotation.y = PI/2
	elif id == Goods.PORTAL:
		body.name = "Teleporter"
		body.global_position = Vector3(5.85,0,12.85)
		body.rotation.y = -2.35
	if id == Goods.ARENA:
		body.name = "Varric"
		body.global_position = Vector3(36.75,0,5.25)
		body.rotation.y = -PI/2
	var extractor := id >= Goods.EXTRACTOR and id < Goods.ARENA
	var smelter := id >= Goods.SMELTER and id < Goods.EXTRACTOR
	var level := id-(Goods.EXTRACTOR if extractor else Goods.SMELTER if smelter else Goods.MILL)+1
	if level in [1,2,3]:
		if extractor:
			body.name = "EssenceRefiner%d" % level
			body.global_position = Vector3(18.6,0,4.0+3.8*(level-1))
			body.rotation.y = -PI/2
		elif smelter:
			body.name = "Smelter%d" % level
			body.global_position = Vector3(-18.6,0,4.0+3.8*(level-1))
			body.rotation.y = PI/2
		else:
			body.name = "Sawmill%d" % level
			# Leave the approach to the western farm alley between mills II and III.
			body.global_position = Vector3([-3.55,-7.4,-13.1][level-1],0,14.06)
			body.rotation.y = PI
	if RegionState.current_id() == "desert":
		# Three work yards. All face the open side of their street.
		if id == Goods.BANKER:
			body.global_position = Vector3(-23.6,.025,-6.45)
			body.rotation.y = -PI/2
		elif id == Goods.AUCTIONEER:
			body.global_position = Vector3(-6.2,.025,23.45)
		elif level in [1,2,3]:
			body.rotation.y = 0
			if extractor:
				body.global_position = Vector3(29.95,.025,3.98+3.28*(level-1))
				body.rotation.y = PI/2
			elif smelter:
				body.global_position = Vector3(36.0,.025,10.6+3.5*(level-1))
				body.rotation.y = -PI/2
			else:
				body.global_position = Vector3(31.4,.025,15.85+3.16*(level-1))
				body.rotation.y = PI/2
	var hit := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(1.48,1.85,1.22) if counter else Vector3(2.2,1.14,1.05)
	if id == Goods.AUCTIONEER:
		shape.size = Vector3(3.46,2.38,1.45)
	elif id == Goods.BANKER:
		shape.size = Vector3(1.58,2.12,1.36)
	elif id in [Goods.GUIDE,Goods.HUNTER]:
		shape.size = Vector3(.84,1.8,.78)
		if id == Goods.HUNTER:
			shape.size.x = 1.18
			hit.position.x = .15
	if id == Goods.ARENA:
		shape.size = Vector3(1.25,2.2,.72)
	elif smelter or extractor:
		shape.size = Vector3(1.48+.45*level,1.56+.57*level,1.78)
	elif level in [1,2,3]:
		shape.size = Vector3(1.7+.38*level,1.44 if level==1 else 2.64,1.36)
	hit.shape = shape
	hit.position.y = shape.size.y*.5
	body.add_child(hit)
	var corners := PackedVector3Array()
	# Leave turning room around the angled smith counter on the cross-market route.
	var margin := .18 if id in [Goods.SMITH,Goods.BANKER] else 0.0
	# Leave room for the player capsule at the turns between the Bazaar workshops.
	if RegionState.current_id() == "desert" and Goods.MILL <= id and id < Goods.ARENA:
		margin = .28
	for sign_pair in [Vector2(-1,-1),Vector2(1,-1),Vector2(1,1),Vector2(-1,1)]:
		corners.append(body.to_global(Vector3(hit.position.x+sign_pair.x*(shape.size.x*.5+margin),0,sign_pair.y*(shape.size.z*.5+margin))))
	body.set_meta("nav_footprint",corners)
	if id == Goods.ARENA:
		var veteran = preload("res://assets/models/varric.glb").instantiate()
		body.add_child(veteran)
		veteran.add_to_group(Cast.CUTAWAY_GROUP)
	elif extractor:
		preload("res://scripts/essence_refiner.gd").new().build(body,level)
	elif smelter:
		preload("res://scripts/smelter.gd").new().build(body,level)
	elif level in [1,2,3]:
		preload("res://scripts/sawmill.gd").new().build(body,level)
	elif id == Goods.PORTAL:
		_enchant()
	elif id == Goods.SMITH:
		_smith()
	elif id == Goods.GUIDE:
		var guide := preload("res://scripts/townsfolk.gd").create("elara")
		body.add_child(guide)
		guide.name = "Elara"
	elif id == Goods.HUNTER:
		_character("hooded_adventurer",1.04,.004,0.)
		_piece(Vector3(.54,.44,.12),Vector3(.32,.88,.32),DARK,true)
		_piece(Vector3(.54,.83,.12),Vector3(.35,.07,.35),BRASS,true)
		_lamp(Vector3(.54,.88,.12))
	elif counter:
		_vendor(id)
	else:
		_bench()
	if id in [Goods.MARKET,Goods.BANKER,Goods.AUCTIONEER,Goods.BENCH,Goods.HUNTER,Goods.SMITH]:
		_join_fittings()
	return body

# A counter contains dozens of little wooden parts. Bake the rigid pieces
# once in counter space, keeping the NPC, lights and hot coals independent.
func _join_fittings() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for part in body.get_children():
		if not part is MeshInstance3D or not part.mesh is PrimitiveMesh:
			continue
		var mat := part.material_override as StandardMaterial3D
		if not mat or mat.emission_enabled:
			continue
		var a: Array = part.mesh.get_mesh_arrays()
		var normal_matrix: Basis = part.transform.basis.inverse().transposed()
		for i in a[Mesh.ARRAY_INDEX]:
			st.set_color(mat.albedo_color)
			st.set_normal((normal_matrix*a[Mesh.ARRAY_NORMAL][i]).normalized())
			st.add_vertex(part.transform*a[Mesh.ARRAY_VERTEX][i])
		part.free()
	st.index()
	var frame := MeshInstance3D.new()
	frame.name = "Counter"
	frame.mesh = st.commit()
	var finish := StandardMaterial3D.new()
	finish.vertex_color_use_as_albedo = true
	finish.roughness = .68
	frame.material_override = finish
	body.add_child(frame)

func _piece(pos: Vector3, size: Vector3, color: String, round_piece := false) -> MeshInstance3D:
	var part := MeshInstance3D.new()
	if round_piece:
		var mesh := CylinderMesh.new()
		mesh.radial_segments = 8
		mesh.rings = 1
		mesh.height = 1
		mesh.top_radius = .5
		mesh.bottom_radius = .5
		part.mesh = mesh
	else:
		part.mesh = BoxMesh.new()
	if not materials.has(color):
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(color)
		if color == BRASS or color == IRON:
			mat.metallic = .38
			mat.roughness = .42
		materials[color] = mat
	part.material_override = materials[color]
	part.position = pos
	part.scale = size
	body.add_child(part)
	return part

func _vendor(id: int) -> void:
	var banker := id == Goods.BANKER
	var cloth := "144036" if banker else WINE
	if id in [Goods.AUCTIONEER,Goods.BANKER]:
		var city := RegionState.current_id()
		var key: String = OFFICERS.get(city,OFFICERS.town)[id]
		var officer := Cast.create(key)
		body.add_child(officer)
		officer.name = "Officer"
		officer.position.z = -.14
		if id == Goods.AUCTIONEER:
			cloth = "9e164c" if city=="desert" else "462069"
			Civic.new().stall(body,city=="desert")
	else:
		_character("pirate_captain",1.11,.03,-.28)
	_piece(Vector3(0,.39,.39),Vector3(1.38,.78,.45),DARK)
	_piece(Vector3(0,.8,.39),Vector3(1.5,.1,.59),OAK)
	_piece(Vector3(0,.86,.4),Vector3(1.22,.025,.62),cloth)
	_piece(Vector3(0,.59,.7),Vector3(1.22,.54,.035),cloth)
	for x in [-.54,.54]:
		_piece(Vector3(x,.59,.725),Vector3(.034,.54,.02),BRASS)
	_piece(Vector3(0,.58,.73),Vector3(.24,.24,.02),BRASS).rotation.z = PI/4
	_piece(Vector3(0,.58,.75),Vector3(.14,.14,.02),cloth).rotation.z = PI/4
	if id == Goods.AUCTIONEER:
		# Auction block with a gavel and rolled contracts.
		_piece(Vector3(.21,.93,.4),Vector3(.51,.12,.43),DARK,true)
		_piece(Vector3(.21,1,.4),Vector3(.45,.04,.39),BRASS,true)
		_piece(Vector3(.21,1.1,.4),Vector3(.19,.31,.19),OAK,true).rotation.x = PI/2
		_piece(Vector3(-.04,1.09,.4),Vector3(.52,.05,.05),DARK)
		for z in [.3,.5]:
			_piece(Vector3(.21,1.1,z),Vector3(.2,.04,.2),BRASS,true).rotation.x = PI/2
		for i in 3:
			_piece(Vector3(.52,.95+i*.07,.39),Vector3(.12,.42,.12),LINEN,true).rotation.x = PI/2
		_lamp(Vector3(-.62,.85,.39))
		return
	if banker:
		_vault()
		return
	for i in 4:
		var h := .06+i*.04
		_piece(Vector3(.11+i*.125,.87+h/2,.38+i%2*.13),Vector3(.15,h,.15),BRASS,true)
	_piece(Vector3(-.38,.93,.4),Vector3(.39,.11,.26),DARK)
	_piece(Vector3(-.38,1,.4),Vector3(.36,.03,.24),LINEN)
	_lamp(Vector3(-.68,.85,.39))

func _lamp(base: Vector3) -> void:
	_piece(base+Vector3.UP*.18,Vector3(.2,.34,.2),IRON)
	var glow := _piece(base+Vector3.UP*.19,Vector3(.21,.22,.21),"ffb12f")
	var mat := glow.material_override as StandardMaterial3D
	mat.emission_enabled = true
	mat.emission = Color("ff922c")
	mat.emission_energy_multiplier = 1.2
	_piece(base+Vector3.UP*.36,Vector3(.27,.06,.27),BRASS)
	var light := OmniLight3D.new()
	light.position = base+Vector3.UP*.32
	light.light_color = Color("ffb64f")
	light.omni_range = 1.9
	light.light_energy = .66
	body.add_child(light)

func _bench() -> void:
	for x in [-.87,.87]:
		for z in [-.36,.36]:
			_piece(Vector3(x,.47,z),Vector3(.17,.94,.17),DARK)
			_piece(Vector3(x,.12,z),Vector3(.19,.13,.19),IRON)
		_piece(Vector3(x,.31,0),Vector3(.13,.15,.93),OAK)
	_piece(Vector3(0,.33,0),Vector3(1.85,.13,.16),PINE)
	_piece(Vector3(0,.8,0),Vector3(2,.2,.91),OAK)
	for i in 4:
		_piece(Vector3(0,.98,(i-1.5)*.27),Vector3(2.24,.15,.26),PINE if i%2 else "a95828")
	for x in [-.92,.92]:
		_piece(Vector3(x,.98,0),Vector3(.11,.17,1.1),IRON)
		_piece(Vector3(x,1.08,.41),Vector3(.06,.03,.06),BRASS,true)
	# Smith's vise with brass screw and sliding handle.
	_piece(Vector3(-.59,1.13,.22),Vector3(.47,.16,.75),IRON)
	for z in [.02,.57]:
		_piece(Vector3(-.59,1.27,z),Vector3(.51,.21,.13),IRON)
		_piece(Vector3(-.59,1.38,z),Vector3(.53,.05,.14),"94a3b5")
	_piece(Vector3(-.59,1.22,.72),Vector3(.13,.24,.13),BRASS,true).rotation.x = PI/2
	_piece(Vector3(-.59,1.22,.8),Vector3(.044,.54,.044),IRON,true).rotation.z = .5
	_piece(Vector3(.23,1.067,.06),Vector3(.69,.018,.71),LINEN).rotation.y = .13
	for i in 3:
		_piece(Vector3(.22,1.08,.21-i*.085),Vector3(.38-i*.06,.008,.016),OAK)
	_piece(Vector3(.36,1.13,-.25),Vector3(.69,.08,.08),DARK).rotation.y = -.32
	_piece(Vector3(.09,1.17,-.34),Vector3(.19,.2,.35),IRON).rotation.y = -.32
	_lamp(Vector3(.92,1.08,-.32))

func _vault() -> void:
	# Banded strongbox, ledger and brass seal.
	_piece(Vector3(.34,1.08,.38),Vector3(.58,.4,.43),DARK)
	_piece(Vector3(.34,1.26,.38),Vector3(.61,.12,.45),PINE)
	for x in [.12,.56]:
		_piece(Vector3(x,1.1,.38),Vector3(.06,.46,.47),BRASS)
	_piece(Vector3(.34,1.17,.624),Vector3(.14,.16,.04),BRASS)
	_piece(Vector3(.34,1.17,.65),Vector3(.04,.08,.025),IRON)
	_piece(Vector3(-.34,.9,.42),Vector3(.57,.065,.37),WINE)
	for x in [-.47,-.21]:
		_piece(Vector3(x,.95,.42),Vector3(.25,.04,.32),LINEN)
		for i in 4:
			_piece(Vector3(x,.975,.34+i*.046),Vector3(.17,.008,.01),OAK)
	_piece(Vector3(-.35,.59,.75),Vector3(.16,.05,.16),BRASS,true).rotation.x = PI/2
	_lamp(Vector3(-.68,.85,.39))

func _character(role: String, height_scale: float, y: float, z: float) -> void:
	var model = preload("res://scripts/glb_util.gd").instantiate("res://assets/models/mob_humanoids/%s.glb" % role)
	body.add_child(model)
	model.add_to_group(Cast.CUTAWAY_GROUP)
	model.position = Vector3(0,y,z)
	model.scale = Vector3.ONE*height_scale
	var animator := model.find_children("*","AnimationPlayer",true,false).front() as AnimationPlayer
	if animator:
		for clip in animator.get_animation_list():
			if clip.to_lower() == "idle":
				animator.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
				animator.play(clip)
				break

func return_gate(parent: Node3D, point: Vector3, spawn: Vector3, visual := true) -> StaticBody3D:
	body = StaticBody3D.new()
	body.name = "FairyBrenda"
	parent.add_child(body)
	body.global_position = point
	body.rotation.y = atan2(spawn.x-point.x,spawn.z-point.z)
	# A spectral gate can be walked through. Do not cut the existing regional navmesh.
	body.collision_layer = 8
	var hit := CollisionShape3D.new()
	var shape := CylinderShape3D.new()
	shape.radius = .65
	shape.height = 2.
	hit.shape = shape
	hit.position.y = 1.
	body.add_child(hit)
	if visual:
		_enchant()
	return body

func _enchant() -> void:
	_character("witch",.9,.12,0.)
	var sigil := MeshInstance3D.new()
	var disc := PlaneMesh.new()
	disc.size = Vector2(2.3,2.3)
	sigil.mesh = disc
	var magic := ShaderMaterial.new()
	magic.shader = preload("res://shaders/teleport_circle.gdshader")
	sigil.material_override = magic
	sigil.position.y = .08
	sigil.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	body.add_child(sigil)
	var glow := StandardMaterial3D.new()
	glow.albedo_color = Color("7dfaff")
	glow.emission_enabled = true
	glow.emission = Color("27e5dc")
	glow.emission_energy_multiplier = 2.2
	for radius in [.68,.86]:
		var ring := MeshInstance3D.new()
		var circle := TorusMesh.new()
		circle.inner_radius = radius-.018
		circle.outer_radius = radius+.018
		circle.rings = 40
		circle.ring_segments = 6
		ring.mesh = circle
		ring.material_override = glow
		ring.position.y = .065
		body.add_child(ring)
	for i in 8:
		var angle := i*PI/4
		var point := Vector3(cos(angle),0,sin(angle))*.77
		var gem := _piece(point+Vector3.UP*.1,Vector3(.1,.1,.1),BRASS)
		gem.rotation.z = PI/4
		if i%2 == 0:
			var mote := _piece(point+Vector3.UP*.28,Vector3(.072,.072,.072),BRASS)
			mote.material_override = glow
			mote.rotation.z = PI/4
			var tween := mote.create_tween().set_loops()
			tween.tween_property(mote,"position:y",1.24,1.3+i*.09).set_trans(Tween.TRANS_SINE)
			tween.tween_property(mote,"position:y",.28,1.3+i*.09).set_trans(Tween.TRANS_SINE)
	var light := OmniLight3D.new()
	light.position = Vector3(0,.6,.48)
	light.light_color = Color("54f0ee")
	light.light_energy = 1.15
	light.omni_range = 2.5
	body.add_child(light)

func _smith() -> void:
	_character("farmer",1.04,.03,-.33)
	# Banded stump, anvil and a small brazier.
	_piece(Vector3(-.25,.31,.3),Vector3(.63,.62,.63),DARK,true)
	for y in [.11,.54]:
		_piece(Vector3(-.25,y,.3),Vector3(.65,.08,.65),IRON,true)
	_piece(Vector3(-.25,.67,.3),Vector3(.58,.14,.43),IRON)
	_piece(Vector3(-.25,.81,.3),Vector3(.32,.23,.3),IRON)
	_piece(Vector3(-.25,.98,.3),Vector3(.82,.18,.4),"667285")
	_piece(Vector3(-.4,1.09,.34),Vector3(.37,.04,.14),BRASS)
	_piece(Vector3(.5,.4,.23),Vector3(.52,.8,.52),IRON,true)
	_piece(Vector3(.5,.8,.23),Vector3(.62,.16,.62),DARK,true)
	for i in 6:
		var ember := _piece(Vector3(.5+.16*cos(i),.89,.23+.16*sin(i)),Vector3(.17,.14,.16),"ec5117")
		ember.rotation.y = i
		var mat := ember.material_override as StandardMaterial3D
		mat.emission_enabled = true
		mat.emission = Color("ff4a0f")
		mat.emission_energy_multiplier = 2.
	var light := OmniLight3D.new()
	body.add_child(light)
	light.position = Vector3(.45,1.1,.19)
	light.light_color = Color("ff8737")
	light.omni_range = 2.6
	var pulse := light.create_tween().set_loops()
	pulse.tween_property(light,"light_energy",1.65,.42)
	pulse.tween_property(light,"light_energy",.85,.33)
