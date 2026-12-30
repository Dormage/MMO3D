extends RefCounted
## Local XY is the face, -Z points out of the palm. Units in the patterns are
## half-widths. All relief, edgework and grip share one surface per design.
const WIDTH := {"shield_aspis": .455, "shield_round": .39, "shield_kite": .28, "shield_tower": .275}
const WOOD := 0
const METAL := 1
const GEM := 2
const HIDE := 3
const IRON := Color("394055")
const LEATHER := Color("683726")
const GOLD := Color("ffbf52")
const RUBY := Color("bc0b2f")
const BLUE := Color("10a6ed")

static var _designs := {}

static func build(model: String, rank: int) -> Node3D:
	var key := model + str(rank)
	if not _designs.has(key):
		_designs[key] = new()._forge(model, rank)
	var root := Node3D.new()
	root.name = model
	var body := MeshInstance3D.new()
	body.name = "Relief"
	body.mesh = _designs[key].mesh
	root.add_child(body)
	root.set_meta("shield_outline", _designs[key].outline)
	return root

var _vertices := PackedVector3Array()
var _normals := PackedVector3Array()
var _colors := PackedColorArray()
var _finish := PackedVector2Array()
var width: float
var tier: int
var field: Color
var recess: Color
var rim: Color
var crest: Color
var highlight: Color
var alloy: int

func _forge(model: String, rank: int) -> Dictionary:
	width = WIDTH[model]
	tier = rank
	alloy = WOOD if rank <= 2 else METAL
	# Preserve deep recesses between the silver, gilt and enamel layers.
	field = Color(["a86436","834224","a0562b","becfe4","d1e3ff","fff0ce"][rank-1])
	recess = Color(["42201b","441b11","164a46","202945","142951","72112b"][rank-1])
	rim = [IRON, Color("b76b34"), Color("ba6c33"), IRON, GOLD, GOLD][rank-1]
	crest = Color(["767786","d88b44","f6ac63","eef7ff","ffb633","ffd676"][rank-1])
	highlight = Color(["afac99","ffbe70","ffdb90","ffffff","ffe7a2","fff6d2"][rank-1])
	var outline: PackedVector2Array
	if model in ["shield_round","shield_aspis"]:
		outline = _circle(Vector2.ZERO,1.,56)
		_shell(outline)
		_disc(model == "shield_aspis")
	else:
		var tower := model == "shield_tower"
		outline = _profile(tower)
		_shell(outline)
		_long_guard(tower)
	_grip()
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _vertices
	arrays[Mesh.ARRAY_NORMAL] = _normals
	arrays[Mesh.ARRAY_COLOR] = _colors
	arrays[Mesh.ARRAY_TEX_UV] = _finish
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/forged_shield.gdshader")
	mesh.surface_set_material(0,mat)
	return {"mesh":mesh, "outline":Transform2D(0., Vector2.ONE*width, 0., Vector2.ZERO)*outline}

func _point(p: Vector2, height: float) -> Vector3:
	return Vector3(p.x,p.y,-height) * width

func _tri(a: Vector3, b: Vector3, c: Vector3, color: Color, finish: int, light := 0.) -> void:
	var normal := (c-a).cross(b-a).normalized()
	var uv := Vector2(finish, light)
	for v: Vector3 in [a,b,c]:
		_vertices.push_back(v)
		_normals.push_back(normal)
		_colors.push_back(color)
		_finish.push_back(uv)

func _circle(center: Vector2, radius: float, count: int) -> PackedVector2Array:
	var loop := PackedVector2Array()
	for i in count:
		loop.push_back(center + Vector2.from_angle(TAU*i/count)*radius)
	return loop

# Join two concentric profiles. Offsetting the heights cuts a bevel instead
# of painting a line. CCW loops viewed in XY have their front at -Z.
func _band(loop: PackedVector2Array, outer: float, inner: float, z0: float, z1: float,
		color: Color, finish := METAL, light := 0.) -> void:
	for i in loop.size():
		var a := _point(loop[i-1]*outer,z0)
		var b := _point(loop[i]*outer,z0)
		var c := _point(loop[i]*inner,z1)
		var d := _point(loop[i-1]*inner,z1)
		_tri(a,b,c,color,finish,light)
		_tri(a,c,d,color,finish,light)

func _shell(loop: PackedVector2Array) -> void:
	var edge := WOOD if tier == 2 else METAL
	var lining := LEATHER if tier<=2 else recess.lightened(.08)
	for i in loop.size():
		_tri(_point(Vector2.ZERO,.04),_point(loop[i],.04),_point(loop[i-1],.04),lining,alloy)
		_tri(_point(Vector2.ZERO,.14),_point(loop[i-1],.14),_point(loop[i],.14),field,alloy)
	# Turn the binding over the back. A narrow bright seam breaks up the
	# edge in the usual high camera view, where little of the face shows.
	_band(loop,.876,1.,.036,.036,rim,edge)
	_band(loop,.855,.876,.039,.036,highlight,edge)
	_band(loop,1.,1.,.036,.071,rim.darkened(.28),edge)
	_band(loop,1.,1.,.071,.093,highlight,edge,.24)
	_band(loop,1.,1.,.093,.154,rim.darkened(.27),edge,.32)
	_band(loop,1.,.963,.154,.193,highlight,edge,1.)
	_band(loop,.963,.895,.193,.193,rim,edge,.22)
	_band(loop,.895,.862,.193,.142,recess,edge)
	if tier >= 2:
		_band(loop,.858,.80,.144,.144,recess,alloy)
		_band(loop,.823,.803,.157,.157,crest,alloy,.25)
	if tier == 3:
		_band(loop,.948,.91,.195,.195,recess)
		_band(loop,.786,.756,.152,.152,crest)
	if tier >= 5:
		_band(loop,.79,.774,.146,.146,rim)
		_band(loop,.943,.92,.196,.196,recess)

# Low-poly repoussé. A faceted ridge from a border to an off-centre peak
# gives the engraved leaves, feathers, rivets and stones real parallax.
func _boss(loop: PackedVector2Array, center: Vector2, foot: float, peak: float,
		color: Color, finish := METAL, light := 0.) -> void:
	var flip := Geometry2D.is_polygon_clockwise(loop)
	const BASE := .14
	for i in loop.size():
		var a := _point(loop[i-1],foot)
		var b := _point(loop[i],foot)
		if flip:
			var tmp := a
			a = b
			b = tmp
		_tri(a,b,_point(center,peak),color,finish,light)
		if foot > .15:
			# Sidewalls tie raised devices back to the plate at grazing angles.
			var u := Vector3(a.x,a.y,-BASE*width)
			var v := Vector3(b.x,b.y,-BASE*width)
			var shade := color.darkened(.42)
			_tri(u,v,b,shade,finish)
			_tri(u,b,a,shade,finish)

func _stud(p: Vector2, r: float, z: float, color: Color, finish := METAL) -> void:
	_boss(_circle(p,r,8),p,z,z+r*.69,color,finish,1. if finish == GEM else .08)

func _leaf(a: Vector2, b: Vector2, w: float, z: float, color: Color,
		finish := METAL, light := 0., bias := .5) -> void:
	var mid := a.lerp(b,bias)
	var side := (b-a).orthogonal().normalized()*w
	_boss([a,mid+side,b,mid-side],mid,z,z+w*.43,color,finish,light)

func _strap(a: Vector2,b: Vector2,w: float,z: float,color: Color,finish: int) -> void:
	var side := (b-a).orthogonal().normalized()*w
	var p := _point(a+side,z)
	var q := _point(b+side,z)
	var r := _point(b-side,z)
	_tri(p,q,r,color,finish)
	_tri(p,r,_point(a-side,z),color,finish)

func _grip() -> void:
	# Two leather anchor pads and a wrapped bar aligned to the holder's palm.
	var grip := .065 / width
	for s: int in [-1,1]:
		var y: float = s * .29
		_strap(Vector2(-.61,y),Vector2(.61,y),.086,.034,LEATHER,HIDE)
		_strap(Vector2(-.58,y),Vector2(.58,y),.029,.031,rim,METAL)
		for x in [-.54,.54]:
			var pin := Vector2(x,y)
			_boss(_circle(pin,.058,8),pin,.03,-.014,highlight)
		var anchor := _circle(Vector2(0,y),.121,10)
		for i in anchor.size():
			var a := _point(anchor[i-1],.04)
			var b := _point(anchor[i],.04)
			var inset := Vector3(0,y*width,.065)
			var u := inset+Vector3(a.x,a.y-y*width,0)*.62
			var v := inset+Vector3(b.x,b.y-y*width,0)*.62
			_tri(u,v,b,IRON,METAL)
			_tri(u,b,a,IRON,METAL)
			_tri(v,u,inset+Vector3.BACK*.024,LEATHER,HIDE)
	var section := _circle(Vector2.ZERO,.044,8)
	for i in section.size():
		var a := section[i-1]
		var b := section[i]
		var u := Vector3(a.x,-.29,grip+a.y)*width
		var v := Vector3(b.x,-.29,grip+b.y)*width
		var span := Vector3.UP*.58*width
		_tri(u,v,v+span,LEATHER,HIDE)
		_tri(u,v+span,u+span,LEATHER,HIDE)

func _disc(aspis: bool) -> void:
	var loop := _circle(Vector2.ZERO,1.,48)
	var count := 12 if aspis else 8
	for i in count:
		var u := Vector2.from_angle(TAU*i/count)
		_stud(u*.93,.039,.194,highlight)
		if tier >= 5:
			for j in [1,3]:
				var pin := u.rotated(j*PI/(2.*count))
				_stud(pin*.931,.017,.202,highlight)
		if tier >= 2:
			var v := u.rotated(PI/count)
			_leaf(v*.88,v*.982,.096,.199,crest,alloy,.48)
			if tier >= 4:
				_leaf(v*.897,v*.966,.05,.22,recess)
	if tier == 1:
		for s: int in [-1,1]:
			var y: float = .46*s
			_strap(Vector2(-.73,y),Vector2(.73,y),.057,.145,IRON,METAL)
			for x in [-.58,.58]:
				_stud(Vector2(x,y),.037,.147,highlight)
	elif aspis:
		_sunburst()
	else:
		_ravens()
	# Stepped boss with a fluted rosette on the three precious metals.
	var r := .33 if aspis else .265
	_band(loop,r+.042,r,.142,.19,recess,alloy)
	_band(loop,r,r-.04,.19,.228,rim,alloy,.32)
	_band(loop,r-.04,r-.076,.228,.228,highlight,alloy)
	if tier >= 4:
		for i in 20:
			var dir := Vector2.from_angle(TAU*i/20.)
			_leaf(dir*(r-.11),dir*(r+.046),.042,.231,crest,METAL,.32,.72)
	_stud(Vector2.ZERO,r-.045,.225,crest if tier<=3 else recess,METAL if tier==1 else alloy)
	if tier == 3:
		_stud(Vector2.ZERO,r*.47,.382,recess)
		_stud(Vector2.ZERO,r*.34,.417,highlight)
	if tier >= 4:
		var size := r*.57
		_boss(_circle(Vector2.ZERO,size,12),Vector2.ZERO,.384,.434,highlight)
		_stud(Vector2.ZERO,size*.76,.421,[crest,BLUE,RUBY if aspis else Color("21e5ca")][tier-4],GEM)

func _sunburst() -> void:
	var count := 8 if tier <= 3 else 12
	for i in count:
		var u := Vector2.from_angle(TAU*i/count)
		var v := u.rotated(PI/count)
		if tier == 6 and i%3 == 0:
			_leaf(u*.17,u*1.105,.171,.149,recess,METAL,.32,.72)
			_leaf(u*.25,u*1.095,.114,.217,crest,METAL,.6,.81)
			_leaf(u*.58,u*1.045,.055,.258,RUBY,GEM,1.,.75)
		else:
			_leaf(u*.215,u*.786,.149,.143,recess,alloy,.0,.61)
			_leaf(u*.235,u*.759,.104,.165,field if tier==5 and i%2 else crest,alloy,.19,.61)
			_leaf(u*.325,u*.70,.036,.201,highlight,alloy,.49,.68)
		if tier in [3,4,5]:
			_leaf(v*.354,v*.65,.056,.149,rim,METAL,.1,.25)
		if tier == 6:
			_leaf(v*.363,v*.745,.082,.148,recess,METAL,.12,.43)
			_leaf(v*.39,v*.701,.043,.194,crest,METAL,.36,.33)
		if tier >= 4:
			_stud(v*.712,.034,.15,recess)
			_stud(v*.712,.022,.17,highlight)

# Opposed ravens. Each hooked beak faces the central jewel and the tips
# of the overlapping pinions describe a spiral around it.
func _ravens() -> void:
	var disk := _circle(Vector2.ZERO,1.,48)
	_band(disk,.776,.31,.148,.148,recess,alloy)
	for s: int in [1,-1]:
		var count := 6 if tier>=4 else 4
		var step := .448/count
		for i in count:
			# Swept, separated flight feathers between the rim and the boss.
			var r := .768-i*step
			var arc := 4.30-i*.225
			var start := 1.94+i*.044
			var n := 9
			for j in n:
				var a := float(j)/n
				var b := float(j+1)/n
				var u := Vector2.from_angle(lerpf(start,arc,a))*s
				var v := Vector2.from_angle(lerpf(start,arc,b))*s
				var taper_a := smoothstep(.44,1.,a)
				var taper_b := smoothstep(.44,1.,b)
				var outer_a := _point(u*r,.153)
				var outer_b := _point(v*r,.153)
				var inner_a := _point(u*(r-step*(1.-taper_a)),.153)
				var inner_b := _point(v*(r-step*(1.-taper_b)),.153)
				var spine_a := _point(u*(r-step*.45*(1.-taper_a)),.184-.031*taper_a)
				var spine_b := _point(v*(r-step*.45*(1.-taper_b)),.184-.031*taper_b)
				var feather := crest if i%2==0 else (field if tier==5 else rim)
				_tri(outer_a,outer_b,spine_a,feather,alloy,.32)
				_tri(spine_a,spine_b,inner_a,feather.darkened(.23),alloy)
				if j+1<n:
					_tri(outer_b,spine_b,spine_a,feather,alloy,.32)
					_tri(spine_b,inner_b,inner_a,feather.darkened(.23),alloy)
		var head := Vector2(-.074,.527)*s
		_boss([Vector2(-.48,.55)*s,Vector2(-.14,.704)*s,Vector2(.11,.63)*s,
				Vector2(.235,.428)*s,Vector2(-.05,.46)*s,Vector2(-.293,.284)*s],
				head,.19,.283,crest,alloy,.18)
		_leaf(Vector2(.036,.58)*s,Vector2(.246,.309)*s,.079,.251,highlight,alloy,.28,.66)
		_stud(head,.06,.277,recess,alloy)
		_stud(head,.031,.311,BLUE if tier>=5 else highlight, GEM if tier>=5 else alloy)
		if tier >= 3:
			_leaf(Vector2(.166,.302)*s,Vector2(.44,.505)*s,.049,.156,crest)
		if tier>=4:
			for j in 3:
				_stud(Vector2(.304+j*.069,.586-j*.039)*s,.024,.154,highlight)
		if tier >= 5:
			_leaf(Vector2(-.16,.63)*s,Vector2(.0,.943)*s,.077,.229,crest,METAL,.32)
		if tier == 6:
			_leaf(Vector2(-.06,.62)*s,Vector2(.26,1.036)*s,.099,.232,rim,METAL,.44)
			_leaf(Vector2(.02,.71)*s,Vector2(.25,1.01)*s,.056,.255,recess,METAL,.41)
			_leaf(Vector2(-.204,.64)*s,Vector2(-.25,1.01)*s,.07,.224,crest,METAL,.28)

# Start at the crown and mirror the left edge. Keep these profiles radial
# so the inset mouldings can follow even the cut-ins under the shoulders.
func _profile(tower: bool) -> PackedVector2Array:
	var side: Array
	if tower:
		side = [[0,2.36],[-.78,2.36],[-1,2.10],[-1,-1.99],[-.75,-2.36],[0,-2.36]]
		if tier >= 3:
			side = [[0,2.36],[-.37,2.12],[-.70,2.12],[-.88,2.34],[-1,2.23],
				[-1,1.58],[-.932,1.38],[-.932,-1.42],[-1,-1.56],[-1,-2.02],[-.63,-2.26],[0,-2.36]]
		if tier == 6:
			side = [[0,2.49],[-.30,2.12],[-.47,2.05],[-.70,2.41],[-.87,2.41],
				[-.91,2.0],[-1.10,1.73],[-.96,1.28],[-.96,-1.18],[-1.07,-1.64],
				[-.96,-2.05],[-.69,-2.32],[-.44,-2.19],[0,-2.49]]
	else:
		side = [[0,1.94],[-.67,1.78],[-1,1.47],[-.94,.37],[-.63,-.88],[0,-1.94]]
		if tier >= 3:
			side = [[0,1.94],[-.56,1.78],[-.54,1.54],[-.65,1.34],[-1,1.26],
				[-.88,.63],[-.81,-.32],[-.60,-.98],[0,-1.94]]
		if tier >= 5:
			side = [[0,2.01],[-.55,1.76],[-.45,1.39],[-.55,1.19],[-.76,1.11],[-1.01,1.27],
				[-1.08,.88],[-.92,.56],[-.795,-.21],[-.815,-.72],[-.55,-1.20],[0,-2.04]]
	var loop := PackedVector2Array()
	for p in side:
		loop.append(Vector2(p[0],p[1]))
	for i in range(side.size()-2,0,-1):
		loop.append(Vector2(-side[i][0],side[i][1]))
	return loop

func _long_guard(tower: bool) -> void:
	var y := .48 if tower else .55
	var center := Vector2(0,y)
	var top := 1.94 if tower else 1.55
	var end := -1.99 if tower else -1.58
	for s: int in [-1,1]:
		var x := float(s)
		var studs := [Vector2(.79,1.74),Vector2(.806,-1.81)] if tower else [Vector2(.773,1.0),Vector2(.58,-.68)]
		for p in studs:
			_stud(Vector2(p.x*x,p.y),.047,.195,highlight)
		if tier >= 5:
			# Beading below the arms of the cross and along the tower rails.
			for i in 6:
				var p := Vector2(.806*x,.87-.39*i) if tower else Vector2((.632-.021*i)*x,.31-.147*i)
				_stud(p,.031,.167,crest)
		if tier == 1:
			var bar := Vector2(.704*x,y)
			_strap(center,bar,.098,.147,IRON,METAL)
			_stud(bar,.057,.151,highlight)
			if tower:
				_strap(Vector2(.65*x,-1.94),Vector2(.65*x,1.94),.064,.153,IRON,METAL)
		elif tower:
			# The hanging vanes beneath the wings echo a portcullis.
			for i in 3:
				var u := x*(.288+.18*i)
				var a := Vector2(u,y)
				var b := Vector2(u,-1.78+.22*i)
				_leaf(a,b,.136,.145,recess,alloy,.0,.32)
				_leaf(a,b+Vector2(0,.15),.082,.17,field if tier==5 else crest,alloy,.28,.32)
			for i in 4:
				var a := center+Vector2(.10*x,.10-.145*i)
				var b := Vector2(.76*x,1.72-.374*i)
				_leaf(a,b,.195,.172,recess,alloy,.0,.52)
				_leaf(a,b,.154,.207,crest,alloy,.25,.52)
				if tier >= 4:
					_leaf(a,b,.052,.252,field if tier==5 else highlight,METAL,.57,.52)
				if tier == 6:
					_leaf(b.lerp(a,.35),b+Vector2(.256*x,.119),.095,.27,rim,METAL,.46,.51)
			if tier >= 3:
				_leaf(Vector2(.73*x,-1.91),Vector2(.73*x,2.21),.085,.222,rim,METAL,.42)
			if tier >= 5:
				_leaf(Vector2(.73*x,1.06),Vector2(.73*x,2.17),.12,.259,crest,METAL,.42,.71)
				_stud(Vector2(.73*x,1.84),.067,.31,RUBY if tier==6 else BLUE,GEM)
		else:
			var elbow := Vector2(.63*x,.75)
			_leaf(center,elbow,.218,.153,recess,alloy)
			_leaf(center,elbow,.14,.205,crest,alloy,.42)
			_leaf(Vector2(.38*x,.68),Vector2(.743*x,.806),.201,.186,rim,alloy,.25,.82)
			if tier>=3:
				_leaf(Vector2(.58*x,.46),Vector2(.185*x,-1.13),.139,.149,recess)
				_leaf(Vector2(.567*x,.415),Vector2(.20*x,-1.08),.084,.18,crest,METAL,.29)
			if tier>=5:
				_leaf(Vector2(.548*x,-.23),Vector2(.44*x,-.881),.054,.155,rim,METAL,.24)
			if tier==6:
				_leaf(Vector2(.1*x,.44),Vector2(.983*x,1.407),.155,.259,crest,METAL,.44)
				_leaf(Vector2(.339*x,.67),Vector2(.96*x,1.35),.069,.316,recess,METAL,.5)
	if tier == 6 and tower:
		_leaf(Vector2(0,-1.35),Vector2(0,-2.36),.235,.198,recess,METAL,.4,.64)
		_leaf(Vector2(0,-1.58),Vector2(0,-2.36),.14,.28,crest,METAL,.54,.56)
		_leaf(Vector2(0,-1.88),Vector2(0,-2.24),.076,.35,RUBY,GEM,1.)
	if tier == 1:
		_strap(Vector2(0,end),Vector2(0,top),.095,.157,IRON,METAL)
		_stud(center,.263,.163,crest)
		return
	# Ridged blade with a flared pommel and a nested lozenge setting.
	_leaf(Vector2(0,top),Vector2(0,end),.28,.157,recess,alloy,.05,.31)
	_leaf(Vector2(0,top),Vector2(0,end),.177,.239,crest,alloy,.36,.31)
	_leaf(Vector2(0,top-.83),Vector2(0,top),.269,.259,rim,alloy,.22,.71)
	if tier >= 4:
		_leaf(center,Vector2(0,end+.06),.059,.291,highlight,METAL,.64,.19)
		_leaf(Vector2(0,top-.554),Vector2(0,top+.033),.118,.344,highlight,METAL,.3)
	_leaf(center-Vector2(0,.59),center+Vector2(0,.59),.39,.309,recess,alloy)
	_leaf(center-Vector2(0,.44),center+Vector2(0,.44),.31,.397,crest,alloy,.4)
	_leaf(center-Vector2(0,.316),center+Vector2(0,.316),.206,.476,
			(RUBY if tier==6 else BLUE) if tier>=5 else highlight,GEM if tier>=5 else alloy,1.)
