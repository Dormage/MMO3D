extends RefCounted
## Miniatures face +Z. UV.x selects a moving part.
const PALETTES := {
	"dove": ["ddd8df", "627c88", "fff2dc"],
	"jay": ["3271bf", "172744", "a6efff"],
	"kite": ["c2693c", "4b2938", "ffd281"],
	"raven": ["31314b", "131328", "646492"],
	"bat": ["553354", "231933", "aa5b68"],
	"butterfly": ["ff9940", "471538", "fff193"],
	"azure": ["0ac2cc", "182555", "befbff"],
	"ghost": ["7caeff", "43337e", "b6fff1"],
	"ash": ["ff6732", "461a34", "ffc74a"],
	"rat": ["927064", "443540", "e49988"],
	"skink": ["958042", "3e3730", "ffbc57"]
}

var surface := SurfaceTool.new()
var coat: Color
var dark: Color
var light: Color

func make(kind: String) -> ArrayMesh:
	var colors: Array = PALETTES[kind]
	coat = Color(colors[0])
	dark = Color(colors[1])
	light = Color(colors[2])
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	if kind in ["rat", "skink"]:
		_runner(kind == "rat")
	elif kind in ["butterfly", "azure", "ash", "ghost"]:
		_moth()
	else:
		_bird(kind == "bat")
	return surface.commit()

func _tri(a: Vector3, b: Vector3, c: Vector3, color: Color, part := 0) -> void:
	var shade := .72 + .28 * absf((b-a).cross(c-a).normalized().y)
	surface.set_color(color * shade)
	surface.set_uv(Vector2(part,0))
	for v: Vector3 in [a, b, c]:
		surface.add_vertex(v)

func _oval(center: Vector3, r: Vector3, color: Color) -> void:
	for i in 6:
		var a := TAU*i/6.0
		var b := TAU*(i+1)/6.0
		var u := center + r * Vector3(cos(a),0,sin(a))
		var v := center + r * Vector3(cos(b),0,sin(b))
		_tri(u, v, center + Vector3.UP*r.y, color)
		_tri(v, u, center - Vector3.UP*r.y, color*.8)

func _runner(rat: bool) -> void:
	_oval(Vector3.ZERO, Vector3(.11,.105,.26), coat)
	_oval(Vector3(0,.01,.19), Vector3(.087,.074,.15), coat)
	for s in [-1.0,1.0]:
		if rat:
			_oval(Vector3(.066*s,.071,.15),Vector3(.048,.05,.024),light)
		else:
			_tri(Vector3(.01*s,.112,0),Vector3(.064*s,.062,0),Vector3(0,.04,-.23),light)
		_oval(Vector3(.048*s,.044,.246), Vector3.ONE*.021, dark)
		for z in [-.12,.12]:
			_tri(Vector3(.035*s,0,z), Vector3(.153*s,-.099,z-.044), Vector3(.13*s,-.099,z+.032),dark,3)
	# Segments allow a travelling bend from rump to tail tip.
	for i in 5:
		var r := .036*(1.-i*.18)
		var a := Vector3(0,-.045,-.145-i*.09)
		var b := a-Vector3(0,0,.09)
		var u := Vector3.RIGHT*r
		var v := Vector3.RIGHT*(r-.00648)
		_tri(a-u,a+u,b+v,light,2)
		_tri(b+v,b-v,a-u,light,2)

func _moth() -> void:
	_oval(Vector3.ZERO, Vector3(.021,.022,.091), dark)
	for s in [-1.0,1.0]:
		for z in [1.0,-1.0]:
			var root := Vector3(.006*s,0,.025*z)
			var tip := Vector3((.20+.038*z)*s,0,.168*z)
			var elbow := Vector3(.12*s,.013,.162*z)
			var edge := Vector3(.185*s,0,.012*z)
			var spot := Vector3(.145*s,.01,.091*z)
			_tri(root,elbow,spot,coat,1)
			_tri(root,spot,edge,coat,1)
			_tri(elbow,tip,spot,dark,1)
			_tri(spot,tip,edge,dark,1)
			_tri(spot,elbow,tip.lerp(spot,.55),light,1)
			_tri(spot,spot.lerp(edge,.7),root.lerp(spot,.55),light,1)
		_tri(Vector3.ZERO, Vector3(.054*s,0,.135),Vector3(.005*s,0,.075),dark)

func _bird(bat: bool) -> void:
	_oval(Vector3.ZERO,Vector3(.106,.116,.25),coat)
	_oval(Vector3(0,.074,.165),Vector3(.093,.099,.106),dark if bat else coat)
	for s in [-1.0,1.0]:
		_oval(Vector3(.068*s,.108,.207),Vector3.ONE*.016,light if bat else Color("100f18"))
		if bat:
			_tri(Vector3(0,.12,.17),Vector3(.095*s,.244,.145),Vector3(.088*s,.095,.16),dark)
		else:
			_tri(Vector3(.048*s,.063,.21),Vector3(0,.087,.33),Vector3(0,.116,.225),Color("ffb446"))
			_tri(Vector3(0,0,-.063),Vector3(.114*s,.03,-.39),Vector3(0,.033,-.31),dark)
		var shoulder := Vector3(.029*s,.034,.103)
		var wrist := Vector3(.327*s,.076,.181)
		var tip := Vector3(.635*s,.015,-.094)
		var base := Vector3(.051*s,.034,-.14)
		_tri(shoulder,wrist,base,coat,1)
		for i in 6:
			var a := base.lerp(tip,i/6.)
			var b := base.lerp(tip,(i+1)/6.)
			var end := a.lerp(b,.55) - Vector3(0,.016,.099*(1.-i/7.))
			var hue := dark if i%2==0 else coat
			_tri(wrist,a,b,hue if bat else coat,1)
			_tri(a,b,end,dark if bat else hue,1)
		_tri(shoulder,wrist,wrist.lerp(base,.18),light,1)
		_tri(wrist,tip,wrist.lerp(base,.18),dark,1)
