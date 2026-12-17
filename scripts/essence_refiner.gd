extends "res://scripts/workshop_mesh.gd"
## Obsidian font, twin conducting pylons, and a suspended celestial orrery.
const STONE := "29203d"
const TILE := "514370"
const GOLD := "ffbf56"
const VIOLET := "b665ff"

func disc(y: float, width: float, height: float, tint: String) -> void:
	_piece(Vector3.UP*y,Vector3(width,height,width),tint,Vector3.ZERO,true)

func halo(center: Vector3, radius: float, tilt: float) -> void:
	for i in 32:
		var a := TAU*i/32
		var b := Basis(Vector3.FORWARD,tilt)*Basis(Vector3.UP,a)
		_piece(center+b.z*radius,Vector3(.21*radius,.035,.035),GOLD,b.get_euler())

func build(body: Node3D, level: int) -> void:
	var y := .65+.13*level
	var focus := Vector3.UP*(y+.57+.12*level)
	disc(.1,1.74,.2,STONE)
	disc(.22,1.55,.05,GOLD)
	disc(y*.5,.92,y,TILE)
	disc(y-.21,1.13,.09,GOLD)
	disc(y-.1,1.43,.2,STONE)
	disc(y,1.5,.07,GOLD)
	for i in 12:
		var a := TAU*i/12
		_piece(Vector3(.704*sin(a),y-.11,.704*cos(a)),Vector3(.11,.11,.06),VIOLET,Vector3(0,a,PI/4))
		_piece(Vector3(.46*sin(a),y*.5,.46*cos(a)),Vector3(.08,y-.17,.09),BRASS,Vector3(0,a,0))
	if level>1:
		for side in [-1,1]:
			var x: float = side*(.62+.15*level)
			var h := focus.y+.12
			_piece(Vector3(x,h*.5,0),Vector3(.27,h,.36),TILE)
			for k in [0.1,.26,h-.27,h]:
				_piece(Vector3(x,k,0),Vector3(.37,.1,.43),GOLD)
			_piece(Vector3(x,h*.58,.19),Vector3(.065,h*.52,.04),VIOLET)
			_piece(Vector3(x,h+.22,0),Vector3(.27,.27,.25),VIOLET,Vector3(0,0,PI/4))
			_piece(Vector3(x*.85,h-.04,0),Vector3(.12,.62,.16),BRASS,Vector3(0,0,side*.86))
	if level==3:
		halo(focus,.89,PI*.5)
		halo(focus,.81,.95)
		halo(focus,.81,-.95)
	_finish(body,Vector3.ZERO,"GildedFont")
	disc(y+.04,1.32,.035,"833bea")
	var pool := _finish(body,Vector3.ZERO,"SpiritPool")
	pool.material_override.emission_enabled = true
	pool.material_override.emission = Color("6c16bd")
	var r := .19+.045*level
	for i in 6:
		var a := Vector3.FORWARD.rotated(Vector3.UP,TAU*i/6)*r
		var b := a.rotated(Vector3.UP,TAU/6)
		for sign_y in [-1,1]:
			var tip: Vector3 = Vector3.UP*r*sign_y*1.65
			var vertices := [a,b,tip] if sign_y==1 else [b,a,tip]
			for v in vertices:
				batch.set_normal(((a+b).normalized()+Vector3.UP*.6*sign_y).normalized())
				batch.set_color(Color("ffeaff" if v==tip else VIOLET if i%2 else "6724c1"))
				batch.add_vertex(v)
	for i in range(level*3):
		var a := TAU*i/(level*3)
		_piece(Vector3(.51*cos(a),.22*sin(2*a),.51*sin(a)),Vector3.ONE*.064,"ffddff",Vector3(.6,a,.8))
	var gem := _finish(body,focus,"SoulPrism")
	gem.material_override.cull_mode = BaseMaterial3D.CULL_DISABLED
	gem.material_override.emission_enabled = true
	gem.material_override.emission = Color("8514c2")
	gem.create_tween().set_loops().tween_property(gem,"rotation:y",TAU,7.0).from(0.0)
	var bob := gem.create_tween().set_loops().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	bob.tween_property(gem,"position:y",focus.y+.11,1.4)
	bob.tween_property(gem,"position:y",focus.y,1.4)
