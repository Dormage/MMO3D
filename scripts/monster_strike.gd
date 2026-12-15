extends Node3D
## Shared clock for authored attacks. X is caster-right, Z points toward the victim.
## Label, primary, highlight, authored contact fraction, offline windup, seal lobes.
const MOVES := {
	"ice_queen": ["Winter's Crown","58caff","edffff",.625,.95,6],
	"vampire_countess": ["Scarlet Swarm","e71359","ffacd4",.625,.85,3],
	"crystal_crocodile": ["Ruby Snap","ff3028","ffd599",.625,.62,8],
	"crystal_serpent": ["Triple Fang","b637ff","ffc761",.56,.72,3],
	"dune_reaver": ["Scissor Sands","ff982d","ff47f5",.625,.76,4],
	"aetherling": ["Aether Spiral","21dcff","e492ff",.57,.55,5],
	"golem1": ["Fault Line","ff6822","ffdf83",.55,.79,5],
	"golem2": ["Amethyst Bloom","ae42ff","ffcbfa",.55,.79,8],
	"golem3": ["Storm Hammer","2174ff","97ffff",.55,.79,4],
	"prismarch": ["Prism Break","40ffea","ff8aff",.667,1.2,7],
	"azure_dragon": ["Thunder Breath","2985ff","c5ffff",.556,1.,6],
	"eclipse_seraph": ["Eclipse Verdict","ffc768","fff4d6",.612,1.59,12]
}
var actor
var move: Array
var start := -1.0
var impact := -1.0
var landed := false
var local_clock := 0.0
var contact := 0.0
var recovery := 0.0
var length_m := 0.0
var height := 0.0
var pieces: MultiMesh
var used := 0
var seal: MeshInstance3D
var ink: ShaderMaterial
var primary: Color
var accent: Color
var origin := Vector3.ZERO
var dest := Vector3.ZERO
var aim: Node3D

func _ready() -> void:
	actor = get_parent()
	move = MOVES[actor.species]
	actor.impact_delay = move[4]
	actor.attack_duration = actor._player.get_animation(actor._clips.attack).length
	contact = actor.attack_duration * move[3]
	recovery = minf(.68,actor.attack_duration-contact)
	top_level = true
	set_physics_process(false)
	hide()

func _build() -> void:
	# Two draws per active caster. No per-particle nodes or light/shadow passes.
	var shard := ArrayMesh.new()
	var verts := PackedVector3Array()
	for i in 4:
		var a := Vector3(cos(i*PI/2),0,sin(i*PI/2))
		var b := Vector3(cos((i+1)*PI/2),0,sin((i+1)*PI/2))
		verts.append_array([a,Vector3.UP*.5,b,b,Vector3.DOWN*.5,a])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	shard.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.vertex_color_use_as_albedo = true
	mat.albedo_color = Color(1.65,1.65,1.65)
	shard.surface_set_material(0,mat)
	pieces = MultiMesh.new()
	pieces.mesh = shard
	pieces.transform_format = MultiMesh.TRANSFORM_3D
	pieces.use_colors = true
	pieces.instance_count = 128
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = pieces
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)
	seal = MeshInstance3D.new()
	seal.mesh = PlaneMesh.new()
	ink = ShaderMaterial.new()
	ink.shader = preload("res://scripts/monster_seal.gdshader")
	ink.set_shader_parameter("lobes",float(move[5]))
	seal.material_override = ink
	seal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(seal)

func _aim_at(point: Vector3) -> void:
	var direction: Vector3 = point-actor.global_position
	length_m = maxf(.45,Vector2(direction.x,direction.z).length())
	height = point.y-actor.global_position.y
	global_position = actor.global_position
	rotation.y = atan2(direction.x,direction.z)
	actor.rotation.y = rotation.y+actor.yaw_offset
	origin = Vector3(0,actor.model_height*.55,actor.body_radius*.65)
	dest = Vector3(0,height+.87,length_m)

func begin(first: float, last: float, target: Node3D) -> void:
	if actor._dead or not is_instance_valid(target):
		return
	if not pieces:
		_build()
	start = first
	impact = last
	aim = target
	landed = false
	primary = Color("ac3aff") if actor.eclipsed() else Color(move[1])
	accent = Color("ff508e") if actor.eclipsed() else Color(move[2])
	ink.set_shader_parameter("tone",primary)
	_aim_at(aim.global_position)
	show()
	actor.combat_pose("attack",(impact-start)*.01+recovery)

func begin_local(target: Node3D) -> void:
	local_clock = 0
	begin(0,actor.impact_delay*100,target)
	set_physics_process(true)

func _physics_process(delta: float) -> void:
	local_clock += delta*100
	sample(local_clock)

func release(tick: float, target: Node3D) -> void:
	if not visible or impact != tick:
		begin(tick-actor.impact_delay*100,tick,target)
	if visible and is_instance_valid(target):
		_aim_at(target.global_position)
		landed = true

func stop_cast() -> void:
	hide()
	set_physics_process(false)
	aim = null
	if not actor._dead and actor._player.current_animation == actor._clips.attack:
		actor._emote_time = 0
		actor._play_idle()

func sample(now: float) -> void:
	if not visible:
		return
	var t := (now-impact)*.01
	if actor._dead or t >= recovery:
		stop_cast()
		return
	var p := clampf((now-start)/maxf(1,impact-start),0,1)
	var r := clampf(t/recovery,0,1) if landed else 0.0
	if not landed and is_instance_valid(aim):
		_aim_at(aim.global_position)
	if actor._player.current_animation == actor._clips.attack:
		actor._emote_time = maxf(.05,recovery-t)
		actor._player.seek(lerpf(contact,actor.attack_duration-.001,r) if landed else contact*p,true)
	if actor._model_sleeping:
		return
	used = 0
	var ground := Vector3(0,height+.08,length_m)
	seal.position = ground
	seal.scale = Vector3.ONE*(.68+actor.body_radius*.38)*(1+.46*r)
	ink.set_shader_parameter("phase",p+r)
	_pattern(p,r,ground)
	if landed:
		_burst(r)
	pieces.visible_instance_count = used

func _line(a: Vector3,b: Vector3,width: float,color: Color) -> void:
	var axis := b-a
	if axis.length_squared()<.000001 or width<.0001:
		return
	var side := axis.cross(Vector3.UP if absf(axis.normalized().y)<.95 else Vector3.RIGHT).normalized()
	var basis := Basis(side*width,axis,side.cross(axis).normalized()*width)
	pieces.set_instance_transform(used,Transform3D(basis,(a+b)*.5))
	pieces.set_instance_color(used,color)
	used += 1

func _rad(a: float) -> Vector3:
	return Vector3(cos(a),0,sin(a))

func _burst(r: float) -> void:
	for i in 20:
		var v := _rad(i*2.4)*(.5+fposmod(i*.738,1.0))+Vector3.UP*(.2+sin(i*4.1))
		var point := dest+v*r-Vector3.UP*r*r
		_line(point,point+v*.34*(1-r),.046*(1-r),accent if i%3 else primary)

func _pattern(p: float,r: float,ground: Vector3) -> void:
	var fade := 1-r
	var travel := smoothstep(.36,1,p)
	var up := Vector3.UP
	var x := Vector3.RIGHT
	var z := Vector3.BACK
	match actor.species:
		"ice_queen":
			for i in 6:
				var spoke := _rad(TAU*i/6+1-p)
				var tip := ground+spoke*(.87-.26*p+.33*r)+up*(2.5*(1-travel)+.25)
				_line(tip,tip+(up+spoke*.38)*p*1.35*fade,.145*fade,primary)
				_line(tip,tip+up*.59*p*fade,.068*fade,accent)
		"vampire_countess":
			for i in 9:
				var f := clampf(travel*1.35-i*.04,0,1)
				var a := i*2.4+p*5+r*4
				var bat := origin.lerp(dest,f-r*.85)+_rad(a)*(.18+.64*sin(f*PI)+r*.45)+up*sin(a*2)*.34
				for sign_x in [-1,1]:
					var elbow: Vector3 = bat+(x*sign_x+up*sin(26*p+21*r+i))*.19*fade
					_line(bat,elbow,.07*fade,primary)
					_line(elbow,elbow+(x*sign_x-up)*.12*fade,.04*fade,Color("641448"))
		"crystal_crocodile":
			for side in [-1,1]:
				for i in 9:
					var bite: Vector3 = origin.lerp(dest,travel)+x*(i-4)*.16+up*side*(.83*(1-travel)+.15+r*.42)-z*absf(i-4)*.08
					_line(bite,bite-up*side*(.2+.22*(i%3))*fade,.085*p*fade,accent)
					_line(bite,bite+x*.21,.074*p*fade,primary)
		"dune_reaver":
			for side in [-1,1]:
				for i in 13:
					var a := (i/12.0-.5)*2.1
					var claw: Vector3 = origin+x*side*.78-up*.35
					var slash: Vector3 = claw.lerp(dest,travel)+x*side*(a+.58*(1-travel))+up*(a*.69-r)+z*(.14-.46*a*a)
					_line(slash,slash+(x*side+up*.69-z*.92*a)*.28,.074*sin((i+1)*PI/14)*p*fade,accent if i%4==0 else primary)
		"crystal_serpent","aetherling":
			var snake: bool = actor.species == "crystal_serpent"
			for i in (3 if snake else 2):
				var last := origin
				# The three necks lunge in sequence in the source clip.
				var lead := (i-1)*.12 if snake else 0.0
				for j in 12:
					var f := clampf(travel-lead*sin(travel*PI)-j*.052,0,1)
					var a := f*TAU*1.4+p*3+i*PI
					var offset := x*(i-1)*(1.04+.72*sin(f*PI))+up*(.76-absf(i-1)*.86+sin(f*PI)*.65) if snake else (x*cos(a)+up*sin(a))*.39
					var point := origin.lerp(dest,f)+offset*(1-f*f)
					if j>0:
						_line(last,point,.095*(1-j/13.)*fade,accent if j<3 else primary)
					last = point
				_line(last,last+up*.28,.115*fade*(1-travel),accent)
		"golem1","golem2","golem3":
			for i in 10:
				var spoke := _rad(i*TAU/10)
				var seed := ground+spoke*(.75+.3*(1-p)+r*.55)
				var rise := p*.21+sin(r*PI)
				if actor.species == "golem1":
					_line(ground,seed,.048*p*fade,accent)
					_line(seed,seed+(up+spoke)*rise*.62,.18*fade,primary)
				elif actor.species == "golem2":
					_line(seed,seed+(up+spoke*.43)*rise*(1.1+.48*(i%2)),.13*fade,primary)
					_line(seed,seed+up*rise*.85,.066*fade,accent)
				else:
					_bolt(origin+spoke*.4,seed.lerp(dest,travel),i,p,r)
		"azure_dragon":
			for i in 5:
				_bolt(origin+_rad(i*1.257)*.35,origin.lerp(dest,travel)+_rad(i*1.257)*r,i,p,r)
		"prismarch":
			for i in 7:
				var spoke := _rad(i*TAU/7+2*p+r)
				var gem := dest+spoke*(1.55*(1-travel)+1.2*r)+up*(1.4*(1-travel)+sin(i*3.)*.28)
				var tint := Color.from_hsv(i/7.,.74,1.)
				_line(gem-up*.49,gem+up*.49,.17*fade,tint)
				_line(gem,gem.lerp(dest,travel),.039*fade,tint)
		"eclipse_seraph":
			for i in 12:
				var spoke := _rad(i*TAU/12+1-p)
				var ray := ground+spoke*(1.1*(1-travel)+r*1.5)
				var tip := ray+up*(3.3*(1-travel)+.24)
				_line(tip,tip+up*(1.25+p*2.2),.12*fade,primary)
				_line(tip+up*.81-spoke*.35,tip+up*.81+spoke*.35,.055*fade,accent)

func _bolt(a: Vector3,b: Vector3,index: int,p: float,r: float) -> void:
	var last := a
	for i in range(1,9):
		var point := a.lerp(b,i/8.)
		if i<8:
			point += _rad(i*12.7+index*4.3+floor((p+r)*19))*.24
		_line(last,point,.046*p*(1-r),accent if i%2 else primary)
		last = point
