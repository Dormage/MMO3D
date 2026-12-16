extends Node3D
## Decorative clusters are local to the region and have no collision.
const Art := preload("res://scripts/island_sanctums.gd")
const UP := Vector3.UP
var rng := RandomNumberGenerator.new()

var sound := AudioStreamPlayer.new()

func _exit_tree() -> void:
	sound.stop()
	sound.stream = null

func _ready() -> void:
	sound.stream = preload("res://assets/worlds/desert_town/caravan.ogg")
	sound.volume_db = -17
	add_child(sound)
	sound.play()
	rng.seed = 1972
	var dust := ShaderMaterial.new()
	dust.shader = preload("res://shaders/island_vapor.gdshader")
	dust.set_shader_parameter("tint",Color("ffcc88"))
	dust.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	for z in [66,87,111,135]:
		var art := _batch()
		for sign_x in [-1,1]:
			for i in 12:
				var x: float = sign_x*rng.randf_range(9.6,17.0)
				var depth: float = z+rng.randf_range(-6,10)
				var y: float = get_parent()._ground_height(x,depth)
				if is_finite(y) and y < -2:
					_agave(art,Vector3(x,y-0.045,depth),rng.randf_range(0.38,1.14),i%4==0)
		_finish(art)
		var haze := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(49,22)
		plane.subdivide_width = 16
		plane.subdivide_depth = 8
		plane.material = dust
		haze.mesh = plane
		haze.position = Vector3(0,-3.22,z)
		haze.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		haze.visibility_range_end = 58
		add_child(haze)
	var garden := _batch()
	for side in [-1,1]:
		var foot := Vector3(2.94*side,0.04,2.96)
		garden.shaft(foot,foot+UP*0.68,0.31,0.52,Color("b35432"),0,10)
		garden.shaft(foot+UP*0.59,foot+UP*0.71,0.56,0.56,Color("249a97"),0,10)
		garden.shaft(foot+UP*0.71,foot+UP*0.75,0.56,0.54,Color("efae42"),0,10)
		_agave(garden,foot+UP*0.72,0.85,true)
		# Flowering vines spilling over the outer pavilion lintel.
		for i in 25:
			var p := Vector3(side*(2.56+i*0.23),5.51,2.53)
			var steps := int(4+3*cos(i*0.57)+rng.randf_range(0,4))
			for j in steps:
				var q := p+Vector3(rng.randf_range(-0.15,0.15),-0.16,0.03)
				garden.shaft(p,q,0.075,0.045,Color("355533"),0,4)
				for k in 3:
					var v := garden.ray(rng.randf_range(0,PI))*rng.randf_range(0.18,0.38)
					var a := v.cross(UP)*0.43
					garden.quad(p,p+v*0.55+a,q+v,p+v*0.55-a,Color("4b893e") if k else Color("28684a"))
				if rng.randf()<0.39:
					var c := q+Vector3.BACK*0.22
					garden.shaft(c,c+UP*0.18,0.045,0.18,Color("e32a70") if j%2 else Color("ff7782"),0.26,5)
				p=q
	_finish(garden)

func _batch() -> Art:
	var art := Art.new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	return art

func _finish(art: Art) -> void:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/bazaar_garden.gdshader")
	art.st.set_material(m)
	art.st.index()
	var patch := MeshInstance3D.new()
	patch.mesh = art.st.commit()
	patch.visibility_range_end = 62
	add_child(patch)

func _agave(art: Art,p: Vector3,s: float,bloom: bool) -> void:
	for i in 20:
		var ray := art.ray(i*2.4)
		var spread := 1.0-i*0.037
		var tip := p+(ray*spread+UP*(1.17-spread*0.81))*s
		var rib := p.lerp(tip,0.52)+UP*s*0.17
		var edge := ray.cross(UP)*s*0.14
		var col := Color("548659").lerp(Color("97bc74"),i*0.048)
		art.quad(p,rib+edge,tip,rib-UP*0.08*s,col)
		art.quad(p,rib-UP*0.08*s,tip,rib-edge,col.darkened(0.22))
	if bloom:
		art.shaft(p,p+UP*1.48*s,0.044*s,0.016*s,Color("879441"))
		for i in 6:
			var a := p+UP*s*(1.04+0.078*i)
			art.shaft(a,a+(art.ray(i*2.4)*0.15+UP*0.18)*s,0.04*s,0.085*s,Color("ff842a"),0.33,5)
