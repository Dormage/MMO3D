extends RefCounted
## Pieces follow the existing joints. All fittings on a joint share one
## surface, including the lining, raised trim and stones. No per-frame rebuild.
const DYES := {
	"cloth": ["89745c","638080","395d89","583886","163964","a9bfd6"],
	"leather": ["795137","a15b30","783322","3e4942","542432","762723"],
	"mail": ["656266","65798d","47607c","90b1bd","3c4561","8ba2b9"],
	"plate": ["505462","6b7989","815d43","45537b","293454","41405a"]
}
const EDGES := {
	"cloth": ["55422f","c5b88e","c0d8e6","deb66e","f0c170","ffce64"],
	"leather": ["4b2c21","c6824b","de9856","c39e74","dfb076","ffc47c"],
	"mail": ["37363e","b0bece","deb381","dcf4ff","ebcb7c","dce7fa"],
	"plate": ["343442","a4b7c8","edb26e","cdf0ff","ffc555","ffe2a4"]
}
const LININGS := {
	"cloth": ["574431","2c5055","1f3058","272045","0e1e3c","496c89"],
	"leather": ["412518","5a2919","481d19","251f1e","311a26","321722"],
	"mail": ["302c31","323644","1b2945","203345","18192c","13162b"],
	"plate": ["252630","282c39","341e1c","171b36","13162a","191729"]
}
const PLAIN := 0
const STEEL := 1
# UV.x is surface finish. UV.y selects a particular light treatment.
const JEWEL := 2
const INLAY := 3
const SIGNATURE := 4
const Aura := preload("res://scripts/weapon_aura.gd")
const FAMILY := {"cloth":0, "leather":1, "mail":2, "plate":3}
const STONE := {"cloth":Color("46cfe8"), "leather":Color("48d5af"), "mail":Color("5baeff"), "plate":Color("ff4723")}
const SILVER := Color("dce8f8")
const INK := Color("100f1a")
static var cache := {}

static func dye(family: String, tier: int) -> Color:
	return Color(DYES[family][tier-1])

static func trim(family: String, tier: int) -> Color:
	return Color(EDGES[family][tier-1])

static func _light_material(shader: Shader, family: String, tier: int) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = shader
	var accent: Color = Aura.COLORS[tier-1]
	if tier==6:
		accent = STONE[family]
	elif tier>=3:
		accent = accent.lerp(STONE[family],.24)
	mat.set_shader_parameter("family",FAMILY[family])
	mat.set_shader_parameter("tier",float(tier))
	mat.set_shader_parameter("accent",accent)
	return mat

static func light_helmet(helmet: MeshInstance3D, crest: MeshInstance3D, family: String, tier: int) -> void:
	if tier<2:
		return
	var pattern := _light_material(preload("res://shaders/armor_crown.gdshader"),family,tier)
	pattern.set_shader_parameter("tint",Aura.COLORS[tier-1])
	helmet.material_overlay = pattern
	if crest:
		_glints(helmet,crest.mesh,tier)

# The crest and helmet share head space. Shoulders use their own local anchors.
static func _glints(part: MeshInstance3D, source: Mesh, tier: int) -> void:
	if not source.has_meta("light_points"):
		return
	var points: PackedVector3Array = source.get_meta("light_points")
	Aura.instances(part,"Aureole",source.get_meta("glint"),points)
	if tier>=5:
		var dust := Aura.sparks(part,points,tier,tier-4,source.get_meta("spark"))
		dust.local_coords = true
		dust.initial_velocity_max = .19
		dust.gravity = Vector3.UP*.28

static func fit(joint: Node3D, piece: String, family: String, tier: int, side := 1.) -> MeshInstance3D:
	var id := "%s_%s_%d" % [piece,family,tier]
	if not cache.has(id):
		cache[id] = new()._make(piece,family,tier)
	var part := MeshInstance3D.new()
	part.name = piece
	part.mesh = cache[id]
	# Author one side in upright coordinates, X out, Z forward. The arm
	# bind axes are rolled relative to the body, and shin Y is elongated.
	match piece:
		"Shoulder","Sleeve":
			part.basis = Basis(Vector3(.61*side,0,-.792).normalized(), Vector3.DOWN,
				Vector3(-.792*side,0,-.61).normalized())
		"Greave":
			part.basis = Basis(Vector3(-side,0,0), Vector3.DOWN*.56, Vector3.BACK)
		"Skirt":
			part.skeleton = ^".."
			part.name = "LeftSkirt" if side>0. else "RightSkirt"
			part.set_meta("gear_slot","legs")
			_fit_waist(part,joint.get_meta("armor_build",0))
		"Belt","Gorget":
			_fit_waist(part,joint.get_parent().get_meta("armor_build",0))
	if piece=="Shoulder":
		_glints(part,part.mesh,tier)
	joint.add_child(part)
	return part

# Width and depth relative to the classic coat, in HeroStyle.BUILD order.
# Keep the skeleton and shared meshes unchanged when the wearer changes build.
const FIT := [Vector2.ONE, Vector2(.94,.91), Vector2(1.09,1.15), Vector2(1.15,1.28)]

static func refit(sk: Skeleton3D, build: int) -> void:
	if sk.get_meta("armor_build",0) == build:
		return
	sk.set_meta("armor_build",build)
	for joint in sk.get_children():
		if joint.get_meta("gear_slot","") not in ["chest","legs"]:
			continue
		var part: MeshInstance3D = joint if joint is MeshInstance3D else joint.get_child(0)
		if part.name in [&"Belt",&"Gorget",&"LeftSkirt",&"RightSkirt"]:
			_fit_waist(part,build)

static func _fit_waist(part: MeshInstance3D, build: int) -> void:
	var size: Vector2 = FIT[build]
	if part.name in [&"Belt",&"Gorget"]:
		part.scale = Vector3(size.x,1.,size.y)
		return
	# The top follows the belt. Taper toward the legs, which stay on the
	# same joints for every build. The skin is private to this actor.
	var limb := "Left" if part.name==&"LeftSkirt" else "Right"
	var side := 1. if limb=="Left" else -1.
	var skin := Skin.new()
	var waist := Basis(Vector3.RIGHT*side*size.x, Vector3.UP, Vector3.BACK*size.y)
	var leg := Basis(Vector3.LEFT*side*size.x, Vector3.DOWN*.74, Vector3.BACK*lerpf(1.,size.y,.65))
	skin.add_named_bind("Hips",Transform3D(waist,Vector3(.116*side*size.x,-.053,.019)))
	skin.add_named_bind(limb+"UpLeg",Transform3D(leg,Vector3.ZERO))
	part.skin = skin

var _pos := PackedVector3Array()
var _norm := PackedVector3Array()
var _pigment := PackedColorArray()
var _uv := PackedVector2Array()
var _anchors := PackedVector3Array()
var dye_color: Color
var edge: Color
var lining: Color
var jewel: Color
var rank: int
var kind: String
var metal: int
var trim_finish: int

func _make(piece: String, family: String, tier: int) -> ArrayMesh:
	kind = family
	rank = tier
	dye_color = dye(kind,rank)
	edge = trim(kind,rank)
	lining = Color(LININGS[kind][rank-1])
	jewel = STONE[kind]
	metal = STEEL if kind in ["mail","plate"] and rank>1 else PLAIN
	trim_finish = STEEL if metal or rank>=3 else PLAIN
	match piece:
		"Shoulder": _shoulder()
		"Sleeve": _sleeve()
		"Gorget": _gorget()
		"Skirt": _skirt()
		"Belt": _belt()
		"Greave": _greave()
		"Crest": _crest()
	var data := []
	data.resize(Mesh.ARRAY_MAX)
	data[Mesh.ARRAY_VERTEX] = _pos
	data[Mesh.ARRAY_NORMAL] = _norm
	data[Mesh.ARRAY_COLOR] = _pigment
	data[Mesh.ARRAY_TEX_UV] = _uv
	# Keep the travelling highlight fixed to the embroidery as the legs bend.
	# Only the top two tiers need a spatial phase.
	if rank>=5:
		var phase := PackedVector2Array()
		phase.resize(_pos.size())
		for i in _pos.size():
			if _uv[i].y==0.:
				continue
			var v := _pos[i]
			match kind:
				"cloth": phase[i].x = v.y*18.-absf(v.x)*8.
				"leather": phase[i].x = v.x*21.+v.y*13.
				"mail": phase[i].x = absf(v.x)*29.-v.z*8.
				"plate": phase[i].x = Vector2(v.x,v.y).length()*16.
		data[Mesh.ARRAY_TEX_UV2] = phase
	if piece=="Skirt":
		var bones := PackedInt32Array()
		var weights := PackedFloat32Array()
		bones.resize(_pos.size()*4)
		weights.resize(_pos.size()*4)
		for i in _pos.size():
			var stride := smoothstep(.0,.30,-_pos[i].y+.012)
			bones[i*4+1] = 1
			weights[i*4] = 1.-stride
			weights[i*4+1] = stride
		data[Mesh.ARRAY_BONES] = bones
		data[Mesh.ARRAY_WEIGHTS] = weights
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,data)
	var mat := _light_material(preload("res://shaders/armor_finish.gdshader"),kind,rank)
	if not _anchors.is_empty():
		mesh.set_meta("light_points",_anchors)
		mesh.set_meta("glint",_sprite(false))
		if rank>=5:
			mesh.set_meta("spark",_sprite(true))
	mat.set_shader_parameter("polish",float(rank-1)/5.)
	mat.set_shader_parameter("brocade",rank>=3 and kind in ["cloth","leather"])
	mat.set_shader_parameter("thread",edge)
	mesh.surface_set_material(0,mat)
	return mesh

func _sprite(spark: bool) -> QuadMesh:
	var mat := _light_material(preload("res://shaders/armor_glint.gdshader"),kind,rank)
	mat.set_shader_parameter("spark",spark)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*(.14 if spark else .12+.06*(rank-4))
	quad.material = mat
	return quad

func _tri(a: Vector3,b: Vector3,c: Vector3,color: Color,finish: int) -> void:
	var n := (c-a).cross(b-a).normalized()
	if n.is_zero_approx(): return
	for v in [a,b,c]:
		_pos.append(v)
		_norm.append(n)
		_pigment.append(color)
		var surface := STEEL if finish>=INLAY else finish
		var mark := finish-1 if finish>=JEWEL else 0
		_uv.append(Vector2(surface,mark))

func _quad(a: Vector3,b: Vector3,c: Vector3,d: Vector3,color: Color,finish: int) -> void:
	_tri(a,b,c,color,finish)
	_tri(a,c,d,color,finish)

# Faceted cords, seams, settings and tapered quills.
func _rod(a: Vector3,b: Vector3,r: float,end: float,color: Color,finish := STEEL) -> void:
	var axis := (b-a).normalized()
	var u := axis.cross(Vector3.UP if absf(axis.y)<.9 else Vector3.RIGHT).normalized()
	var v := axis.cross(u)
	var prev := u
	for i in range(1,7):
		var angle := TAU*i/6.
		var next := u*cos(angle)+v*sin(angle)
		_quad(a+prev*r,b+prev*end,b+next*end,a+next*r,color,finish)
		prev = next

func _gem(p: Vector3,w: float,h: float,color: Color,finish := JEWEL) -> void:
	var points := [Vector3.UP*h,Vector3.RIGHT*w,Vector3.DOWN*h,Vector3.LEFT*w]
	for i in 4:
		_tri(p+points[i-1],p+points[i],p+Vector3.BACK*w*.68,color,finish)

func _clasp(p: Vector3,w: float,h: float) -> void:
	_gem(p,w,h,edge,trim_finish)
	_gem(p+Vector3.BACK*w*.32,w*.72,h*.72,INK,PLAIN)
	_gem(p+Vector3.BACK*w*.52,w*.54,h*.56,jewel)

# Horizontal rings with a dipped front or a lifted outer lip.
func _ring(y: float, rx: float, rz: float, shift := 0., lift := 0., dip := 0.) -> PackedVector3Array:
	var points := PackedVector3Array()
	for i in 16:
		var a := i*TAU/16.
		points.append(Vector3(shift+rx*sin(a),y+lift*pow(maxf(0.,sin(a)),3.)-dip*pow(maxf(0.,cos(a)),4.),rz*cos(a)))
	return points

func _join(a: PackedVector3Array,b: PackedVector3Array,color: Color,finish := PLAIN) -> void:
	for i in a.size():
		_quad(a[i-1],a[i],b[i],b[i-1],color,finish)

func _shoulder() -> void:
	var heavy := kind=="plate"
	var width := float({"cloth":.118,"leather":.128,"mail":.142,"plate":.160}[kind])+.007*rank
	if heavy and rank==6:
		width += .023
	var tiers := 1
	if kind!="cloth": tiers += int(rank>=3)+int(rank>=5)
	if heavy: tiers += 1
	var center := .026+.004*rank
	var flare := (.018+.013*rank) if heavy else (.009*rank if kind=="mail" else 0.)
	var top := _ring(.088,width*.44,width*.45,center)
	_join(_ring(.101,0.,0.,center),top,dye_color,metal)
	for i in tiers:
		var w := width*(1.-i*.085)
		var y := -.064-.053*i
		var lip := flare if i==0 else .01
		var bottom := _ring(y,w,w*.91,center,lip,.023)
		var shoulder := _ring(y+.024,w*.985,w*.9,center,lip,.019)
		if i==0:
			var ridge := _ring(.043,w*.9,w*.81,center,lip)
			_join(top,ridge,dye_color.lightened(.07),metal)
			top = ridge
		var shell := SILVER if rank==6 and ((i==0 and heavy) or (i>0 and kind=="mail")) else dye_color
		if rank==6 and kind=="cloth":
			# A blue facing separates the luminous fringe from the silver robe.
			shell = lining
		_join(top,shoulder,shell.darkened(.08*i),metal)
		_join(shoulder,bottom,edge if rank>=2 else lining,trim_finish)
		top = _ring(y-.012,w*.81,w*.74,center,lip*.55,.017)
		_join(bottom,top,lining)
	_join(top,_ring(-.065-.055*tiers,0.,0.,center),lining)
	if rank>=3:
		var crest := Vector3(center,.005,width*.92)
		_gem(crest,.035,.044,edge,INLAY if rank==3 else trim_finish)
		if rank>=4:
			_clasp(crest+Vector3.BACK*.008,.031,.042)
			_anchors.append(crest+Vector3.BACK*.05)
		for s in [-1,1]:
			var p := Vector3(center+s*width*.66,-.023,width*.64)
			_rod(p,p+Vector3.BACK*.013,.012,.005,edge)
	if rank>=5 and kind in ["mail","plate"]:
		var h := (.28 if rank==6 else .23) if heavy else .17
		for i in (3 if rank==6 else 1):
			var a := Vector3(center+width*.73,.013,-.064+i*.061)
			var b := Vector3(center+width*1.16+.018,h-.040*i,a.z-.048)
			_rod(a,b,.055 if heavy else .034,.001,SILVER if metal else lining)
			_rod(a+Vector3.BACK*.039,b,.016,0.,edge,SIGNATURE)
			_anchors.append(b)
	if rank==6 and kind=="leather":
		for i in 3:
			var root := Vector3(width*.78,.05,.106-i*.063)
			var tip := Vector3(width*1.41,.138-i*.015,.005-i*.079)
			_rod(root,tip,.042,0.,lining)
			_rod(root+Vector3.BACK*.032,tip,.012,0.,edge,SIGNATURE)
			_anchors.append(tip)
	if rank>=4 and kind=="cloth":
		# Folded epaulette with a gold fringe.
		for i in 6:
			var angle := .48+.43*i
			var a := Vector3(center+sin(angle)*width,-.052,cos(angle)*width*.9)
			_rod(a,a+Vector3(.014,-.062-.022*sin(angle),0),.011,.005,edge,INLAY)
			if rank==6 and i%2==1:
				_anchors.append(a)

func _sleeve() -> void:
	var w := .085+.003*rank
	var bell := kind=="cloth"
	var hand := w*(1.22 if bell else .87)
	var top := _ring(-.044,w,w,0.,.019)
	var rim := _ring(-.060,w+.005,w+.005,0.,.019)
	var end := _ring(-.193,hand,hand)
	_join(top,rim,edge,trim_finish)
	_join(rim,end,dye_color,metal)
	_join(end,_ring(-.212,hand*.98,hand*.98),edge,INLAY if bell and rank>=3 else trim_finish)
	if rank>=3:
		_join(_ring(-.154,hand*1.05,hand*1.05),_ring(-.163,hand*1.05,hand*1.05),lining)
		for i in 8:
			var d := Vector3(sin(i*PI/4.),0,cos(i*PI/4.))
			var a := d*(w+.003)+Vector3.DOWN*.056
			var b := d*(hand+.004)+Vector3.DOWN*.19
			_rod(a,b,.007,.003,edge,INLAY if i%2==0 and kind in ["cloth","leather"] else trim_finish)
	if rank>=5: _clasp(Vector3(.013,-.122,maxf(w,hand)),.025,.046)
	if kind=="plate" and rank==6:
		var tip := Vector3(0,-.236,.093)
		var ridge := Vector3(0,-.139,.124)
		for s in [-1,1]:
			var corner := Vector3(.086*s,-.106,.084)
			_tri(corner,tip,ridge,SILVER,STEEL)
			_rod(corner,tip,.01,.002,edge,SIGNATURE)

func _greave() -> void:
	var w := (.112 if kind=="plate" else .094)+.004*rank
	var top := _ring(-.07,w,w,.003,.018,.03)
	var rim := _ring(-.092,w+.004,w+.004,.003,.018,.03)
	var bottom := _ring(-.342,.091,.096)
	_join(top,rim,edge,trim_finish)
	_join(rim,bottom,dye_color,metal)
	_join(bottom,_ring(-.365,.093,.10),lining)
	if rank>=3:
		for s in [-1,1]:
			_rod(Vector3(s*w*.65,-.100,w*.76),Vector3(s*.021,-.355,.101),.011,.004,edge,INLAY)
	if rank>=4 or kind=="plate":
		_gem(Vector3(0,-.084,w*.93),w*.88,.123,lining,metal)
		_gem(Vector3(0,-.084,w*1.05),w*.71,.10,SILVER if metal and rank>=4 else dye_color,metal)
		if rank>=5: _clasp(Vector3(0,-.084,w*1.45),.035,.059)

# Curved breast panels in Spine2 space. The front ridge is proud of the
# belted coat and the sides taper away under the arm joints.
func _bib(y: float,drop: float,width: float,depth: float) -> PackedVector3Array:
	var pts := PackedVector3Array()
	for i in range(-6,7):
		var x := i/6.
		pts.append(Vector3(x*width,y-drop*(1.-absf(x)),depth*(1.-.52*x*x)-.024*absf(x)))
	return pts

func _panel(a: PackedVector3Array,b: PackedVector3Array,color: Color,finish: int) -> void:
	for i in range(1,a.size()):
		_quad(a[i-1],a[i],b[i],b[i-1],color,finish)

func _gorget() -> void:
	var heavy := kind=="plate"
	var width := .213 if heavy else .191
	var neck := _ring(.148,.118,.123)
	var rim := _ring(.128,.134,.139)
	_join(neck,rim,edge,trim_finish)
	_join(rim,_ring(.079,width,.18,0.,0.,.04),lining,metal)
	var start := _bib(.094,.071,width,.191)
	if heavy or (kind=="leather" and rank>=3):
		for i in range(3,-1,-1):
			var y := .046-.054*i
			var z := .224-.008*i+.012*maxi(0,i-1)
			var upper := _bib(y+.049,.066,width,z-.022)
			var lower := _bib(y,.074,width,z)
			_panel(upper,lower,dye_color.darkened(.055*i),metal)
			_panel(lower,_bib(y-.013,.074,width,z-.003),edge if rank>=3 else lining,trim_finish)
	var outer := _bib(.051,.093,width,.221)
	_panel(start,outer,SILVER if metal and rank>=4 else dye_color,metal)
	_panel(outer,_bib(.035,.093,width,.227),edge,trim_finish)
	if kind=="mail":
		for j in (3 if rank>=5 else 1):
			var curve := _bib(.012-.042*j,.108,width,.239)
			for k in curve.size():
				var x := absf(curve[k].x)/width
				curve[k].y -= .037*sin(x*PI)
			for i in range(1,curve.size()):
				_rod(curve[i-1],curve[i],.008,.008,edge if j==0 else SILVER,INLAY if j!=1 else STEEL)
				if rank>=5: _gem(curve[i],.009,.013,SILVER,STEEL)
	if kind=="leather":
		for i in range(-5,5):
			var x := i*.033
			var p := Vector3(x,-.061+x*.69,.252-.47*x*x)
			var q := Vector3(x+.033,-.061+(x+.033)*.69,.252-.47*(x+.033)*(x+.033))
			_quad(p+Vector3.UP*.026,q+Vector3.UP*.026,q-Vector3.UP*.026,p-Vector3.UP*.026,Color("713c29"),PLAIN)
			for side in [-1,1]:
				var offset: Vector3 = Vector3.UP*side*.024
				_rod(p+offset,q+offset,.006,.006,edge,INLAY if rank>=3 else trim_finish)
			if i in [-3,2] and rank>=3:
				var across := Vector3(.016,.011,0)
				var up := Vector3(-.017,.025,0)
				var buckle := p+Vector3.BACK*.009
				for sign_x in [-1,1]:
					var a: Vector3 = buckle+(across+up)*sign_x
					var b: Vector3 = buckle+(across-up)*sign_x
					_rod(a,b,.006,.006,SILVER)
					_rod(b,b-across*2.*sign_x,.006,.006,SILVER)
	if rank>=3:
		for side in [-1,1]:
			var p := Vector3(.049*side,.004,.229)
			var q := Vector3(.15*side,.069,.153)
			_rod(p,q,.017,.007,edge,INLAY if kind=="cloth" else STEEL)
			if rank>=5:
				for i in 4:
					var v := p.lerp(q,i*.23)
					_rod(v,v+Vector3(.026*side,-.061+.009*i,.009),.014,.001,SILVER if metal else edge)
		var pin := Vector3(0,-.055,.258 if kind=="leather" else .237)
		if rank>=4:
			_clasp(pin,.045 if heavy else .034,.058)
		else:
			_gem(pin,.029,.04,edge,INLAY)
	if rank==6 and kind=="mail":
		for i in range(-5,6):
			var x := i*.024
			var p := Vector3(x,-.046+absf(x)*.63,.244-1.6*x*x)
			_rod(p,p+Vector3(0,-.061+.028*absf(x)*7.,.007),.011,.001,Color("ffc86d"),SIGNATURE)
	if rank==6 and heavy:
		_clasp(Vector3(0,-.196,.244),.056,.074)
		for s in [-1,1]:
			_rod(Vector3(s*.024,-.168,.245),Vector3(s*.146,-.057,.196),.021,.001,SILVER,SIGNATURE)

# The coat is shallower at the small of the back than at the buckle.
func _waist_ring(y: float, width: float, depth: float) -> PackedVector3Array:
	var ring := _ring(y,width,depth)
	for i in ring.size():
		if ring[i].z<0.:
			ring[i].z *= .69
	return ring

# Belt and centre flap follow the pelvis so a stride never pulls them apart.
func _belt() -> void:
	var top := _waist_ring(.126,.229,.211)
	var bottom := _waist_ring(.056,.241,.224)
	_join(top,bottom,lining,metal)
	# Fold the belt inward to the shirt, including the hollow at the back.
	var lip := top
	if rank>=3:
		lip = _waist_ring(.135,.23,.213)
		_join(lip,top,edge,trim_finish)
		_join(bottom,_waist_ring(.046,.241,.224),edge,trim_finish)
	_join(lip,_ring(.12,.115,.084),lining)
	var buckle := Vector3(0,.088,.234)
	if rank>=4:
		_clasp(buckle,.06,.062)
	else:
		_gem(buckle,.046,.039,edge,INLAY if rank==3 else trim_finish)
	if rank<3 and kind!="plate":
		return
	# Keep the rear overlap on the belt when the thighs move apart.
	var hem := _ring(-.183,.323,.26)
	var seam := _ring(-.2,.326,.266)
	for i in range(5,12):
		_quad(bottom[i-1],bottom[i],hem[i],hem[i-1],dye_color,metal)
		_quad(hem[i-1],hem[i],seam[i],seam[i-1],edge,trim_finish)
	var end := -.395 if kind=="cloth" else -.269
	var path := [Vector3(-.085,.06,.222),Vector3(-.103,-.154,.311),
		Vector3(-.075,end+.063,.315),Vector3(0,end,.319),
		Vector3(.075,end+.063,.315),Vector3(.103,-.154,.311),Vector3(.085,.06,.222)]
	var mid := Vector3(0,-.153,.342)
	for i in path.size():
		_tri(path[i-1],path[i],mid,dye_color,metal)
		_rod(path[i-1],path[i],.008,.008,edge,trim_finish)
	if rank>=4:
		_rod(buckle,mid,.012,.008,edge)
		_rod(mid,path[3],.008,.002,edge,INLAY)
		_clasp(mid,.038,.06)
		if rank==6:
			for side in [-1,1]:
				_rod(mid,Vector3(side*.081,-.099,.309),.011,.003,SILVER)

# Two split skirts on the upper legs leave room for a full running stride.
func _skirt() -> void:
	var robe := kind=="cloth"
	var drop := (.31+.064*rank) if robe else (.23+.029*rank)
	var last := PackedVector3Array()
	var splits := [0.,.13,.37,.57,.78,.87,.92,.975,1.]
	for t: float in splits:
		var row := PackedVector3Array()
		for i in 13:
			var a := lerpf(-.61,PI+.68,i/12.)
			var pleat := .009*cos(i*PI) if robe else 0.
			var x := (.155+.039*t+pleat+.017*sin(t*PI))*sin(a)
			var z := (.216+.028*t+pleat+.009*sin(t*PI))*cos(a)
			if z<0.:
				z *= lerpf(.69,1.,smoothstep(0.,.18,t*drop))
			var y: float = .084-t*drop + t*(.07*maxf(0.,-sin(a))+.027*cos(a))
			row.append(Vector3(x,y,z))
		if not last.is_empty():
			for i in range(1,row.size()):
				var border: bool = i in [1,12] or t>=.92
				var ribbon: bool = t in [.92,1.] or (i in [1,12] and rank>=4 and robe)
				var color := edge if ribbon else (lining if border else dye_color)
				if not border and not robe and t in [.37,.78]:
					color = color.darkened(.22)
				_quad(last[i-1],last[i],row[i],row[i-1],color,trim_finish if ribbon else metal)
			if rank>=4:
				for i in [1,11]:
					_rod(last[i],row[i],.007,.007,edge,INLAY if robe else STEEL)
		last = row
	if rank>=4:
		# A raised, tapered panel sits over each thigh. Trace its edge with
		# embroidery for the robe and a hard bevel for articulated tassets.
		var a := Vector3(-.039,.042,.224)
		var b := Vector3(.096,.062,.197)
		var c := Vector3(.139,.21-drop,.203)
		var d := Vector3(.054,.103-drop,.252)
		var e := Vector3(-.046,.18-drop,.253)
		var mid := Vector3(.044,.109-drop*.57,.282)
		var path := [a,b,c,d,e]
		for i in 5:
			var tone := lining if robe or kind=="mail" else dye_color
			_tri(path[i-1],path[i],mid,tone,metal)
			_rod(path[i-1],path[i],.006,.006,edge,trim_finish)
		if rank>=5:
			for pt: Vector3 in [a,b,c,e]:
				_rod(pt.lerp(mid,.23),mid+Vector3.BACK*.007,.002,.01,edge,SIGNATURE if kind!="mail" else STEEL)
			_clasp(mid+Vector3.BACK*.009,.032,.058)
		if rank==6 and robe:
			for i in 4:
				var p := mid.lerp(d,.28+.16*i)+Vector3.BACK*.006
				_gem(p,.013,.022,edge,SIGNATURE)

func _crest() -> void:
	var hood := kind in ["cloth","leather"]
	var heavy := kind=="plate"
	var radius := .309 if hood else .265
	var y := .36 if hood else .272
	var jewel_pos := Vector3(0,y,radius+.013)
	if heavy and rank>=3:
		# Two swept cheek plates leave the eyes visible until the closed T6 visor.
		for s in [-1,1]:
			var top := Vector3(.224*s,.245,.152)
			var chin := Vector3(.158*s,-.022,.186)
			var cheek := Vector3(.099*s,.073,.25)
			_tri(top,chin,cheek,dye_color,STEEL)
			_rod(top,cheek,.016,.009,edge)
			_rod(cheek,chin,.009,.005,edge)
		if rank==6:
			for s in [-1,1]:
				var side := Vector3(s*.22,.207,.166)
				var nose := Vector3(0,.134,.323)
				var jaw := Vector3(0,-.096,.249)
				var ear := Vector3(s*.185,.003,.164)
				_quad(nose,side,ear,jaw,dye_color,STEEL)
				_quad(side,nose,nose+Vector3.UP*.055,side+Vector3.UP*.056,INK,PLAIN)
				_rod(side,nose+Vector3.UP*.01,.012,.018,jewel,SIGNATURE)
				_rod(side+Vector3.UP*.05,nose+Vector3.UP*.059,.026,.014,SILVER)
				_rod(jaw,ear,.013,.006,edge)
			_rod(Vector3(0,.193,.325),Vector3(0,-.096,.25),.025,.006,SILVER)
	if hood:
		# Raised arc along the opening of the hood.
		for s in [-1,1]:
			for i in 6:
				var t := i/6.
				var a := Vector3(s*.22*t,.378-.135*t*t,.321-.069*t*t)
				var b := Vector3(s*.22*(t+.1667),.378-.135*pow(t+.1667,2),.321-.069*pow(t+.1667,2))
				_rod(a,b,.009,.009,edge,INLAY)
	else:
		_join(_ring(.266,.265,.269),_ring(.292,.26,.267),edge,STEEL)
	if rank>=4:
		_clasp(jewel_pos,.035,.057)
		_anchors.append(jewel_pos+Vector3.BACK*.037)
	if rank<5:
		return
	if kind=="cloth":
		for s in [-1,1]:
			for i in 3:
				var p := Vector3(s*(.032+.046*i),.38-.01*i*i,.328-.01*i*i)
				_gem(p,.028,.052-.01*i,edge,STEEL)
		if rank==6:
			_join(_ring(.522,.233,.233),_ring(.536,.236,.236),edge,SIGNATURE)
			for i in 8:
				var angle := i*TAU/8.
				var p := Vector3(.235*sin(angle),.533,.235*cos(angle))
				_gem(p,.015,.033,jewel)
				_anchors.append(p)
	elif kind=="leather":
		# A single spray of quills pinned to the side of the hood.
		var pin := Vector3(-.231,.266,.196)
		for i in (3 if rank==6 else 1):
			var tip := pin+Vector3(-.091-.047*i,.238-.052*i,-.126-.064*i)
			var mid := pin.lerp(tip,.64)
			var wing := Vector3(.047,.024,0)
			_quad(pin,mid-wing,tip,mid+wing,dye_color.lightened(.09*i),PLAIN)
			_rod(pin,tip,.011,.002,edge,SIGNATURE)
			_anchors.append(tip)
		_clasp(pin,.039,.049)
	else:
		for s in [-1,1]:
			for i in (3 if rank==6 else 1):
				var root := Vector3(s*(radius-.057),y-.07-.036*i,.159-.05*i)
				var end := root + Vector3(s*(.087+.021*i),(.30 if heavy else .15)-i*.038,-.131)
				if not heavy:
					end += Vector3(.056*s,0,-.076)
				var mid := root.lerp(end,.53)+Vector3(s*.036,-.018,.027)
				_rod(root,mid,.052,.038,SILVER)
				_rod(mid,end,.038,0.,SILVER)
				_rod(root+Vector3.BACK*.045,mid+Vector3.BACK*.034,.013,.009,lining,INLAY)
				_rod(mid+Vector3.BACK*.034,end,.009,.001,lining,SIGNATURE)
				_anchors.append(end)
