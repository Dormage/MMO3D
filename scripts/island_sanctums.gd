extends RefCounted
## Flat clearings on the authored island. One geometry batch and one animated
## mote batch per site. Only the masonry bases need collision.
const HOMES := {"prismarch":Vector3(24,0,-4), "azure_dragon":Vector3(-28,0,34),
	"eclipse_seraph":Vector3(-31,4,-36)}
const UP := Vector3.UP
const X := Vector3.RIGHT
const Z := Vector3.BACK
var rng := RandomNumberGenerator.new()
var st: SurfaceTool
var walls := PackedVector3Array()
var origin: Vector3
var stone: Color
var trim: Color
var glow: Color
var kind: int

func tri(a: Vector3,b: Vector3,c: Vector3,col: Color,lit:=0.0) -> void:
	st.set_normal((c-a).cross(b-a).normalized())
	st.set_color(col)
	st.set_uv(Vector2(lit,0))
	for v in [a,b,c]:
		st.add_vertex(v)

func quad(a: Vector3,b: Vector3,c: Vector3,d: Vector3,col: Color,lit:=0.0) -> void:
	tri(a,b,c,col,lit)
	tri(a,c,d,col,lit)

func ray(t: float) -> Vector3:
	return X*cos(t)+Z*sin(t)

func shaft(a: Vector3,b: Vector3,r: float,s: float,col: Color,lit:=0.0,n:=6) -> void:
	var axis := (b-a).normalized()
	var u := axis.cross(Z if absf(axis.z)<0.9 else X).normalized()
	var v := axis.cross(u)
	for j in n:
		var t := TAU*(j+0.5)/n
		var m := u*cos(t)+v*sin(t)
		var k := u*cos(t+TAU/n)+v*sin(t+TAU/n)
		var face := col.darkened(0.055*(j%3))
		tri(a+m*r,b+m*s,a+k*r,face,lit)
		if s>0:
			tri(a+k*r,b+m*s,b+k*s,face,lit)
			tri(b,b+k*s,b+m*s,col,lit)

func pillar(p: Vector3,h: float) -> void:
	var n := 8 if kind==2 else 4
	shaft(p-UP*0.16,p+UP*0.33,1.0,0.89,stone,0,n)
	shaft(p+UP*0.33,p+UP*0.48,0.83,0.74,trim,0,n)
	var steps := ceili(h/0.8)
	for i in steps:
		var foot := p+UP*(0.48+h*i/steps)
		shaft(foot,foot+UP*(h/steps-0.017),0.64,0.61,stone.lightened(rng.randf()*0.16),0,n)
	# Hanging ivy drapes down one corner of each capital.
	for j in 3:
		var end := p+UP*(h+0.6)+Z*0.58+X*(0.17*j-0.31)
		for k in (5+j*2):
			var next := end-UP*0.18+X*0.065*sin(k*1.6+j)
			var side := X*(0.16 if k%2==0 else -0.16)
			tri(end,next,next+side+Z*0.09,Color("5e954d").lightened(0.08*j))
			end = next
	var cap := p+UP*(h+0.48)
	shaft(cap,cap+UP*0.22,0.65,0.85,trim,0,n)
	shaft(cap+UP*0.22,cap+UP*0.39,0.87,0.85,stone,0,n)
	shaft(cap-UP*0.22,cap-UP*0.15,0.66,0.66,glow,1,n)
	for j in 4:
		var a := origin+p+ray(j*PI/2+PI/4)*0.92
		var b := origin+p+ray((j+1)*PI/2+PI/4)*0.92
		var lift := UP*(h+0.9)
		walls.append_array([a,b,b+lift,a,b+lift,a+lift])

func crown() -> void:
	var center := -Z*5.6+UP*4.8
	for side in [-1,1]:
		var p: Vector3 = -Z*5.6+X*3.65*side
		pillar(p,3.8)
		pillar(Vector3(6.6*side,0,-1.7),1.2 if side<0 else 2.0)
		if kind==0:
			for i in 3:
				var a: Vector3 = p+UP*4.67+X*side*(i-1)*0.38
				shaft(a,a+UP*(2.5-abs(i-1)*1.25)+X*side*(i-1)*0.5,0.41,0,glow,0.45)
			shaft(p+UP*4.65,center+UP*1.6+X*side*1.4,0.43,0.29,stone)
		elif kind==1:
			# Upturned eaves and pendant bells.
			for i in 4:
				var a: Vector3 = center+X*side*(3.6+0.55*i)+UP*0.36
				shaft(a,a+UP*(1+i*0.36)+X*side*1.35,0.38,0,trim)
			var hook: Vector3 = center+X*side*4.9
			shaft(hook,hook-UP*1.2,0.035,0.035,trim)
			shaft(hook-UP*1.2,hook-UP*1.72,0.14,0.34,glow,0.8)
		else:
			# Ivory pinions flank a suspended eclipsed sun.
			for i in 6:
				var base: Vector3 = p+UP*(3.7-i*0.48)
				var tip: Vector3 = base+X*side*(2.5-i*0.22)+UP*(3.8-i*0.51)
				shaft(base,tip,0.58,0,Color("fff1ce"))
				shaft(base+Z*0.31,tip,0.105,0,trim,0.4)
	if kind==1:
		shaft(center-X*5.65,center+X*5.65,0.42,0.42,stone,0,4)
		shaft(center-X*5.85+UP*0.34,center+X*5.85+UP*0.34,0.19,0.19,trim)
		shaft(center-X*4-UP*0.94,center+X*4-UP*0.94,0.16,0.16,trim)
	else:
		center += UP*1.55
		var count := 32 if kind==2 else 4
		for i in count:
			var a := TAU*i/count
			var b := TAU*(i+1)/count
			var dir := X*cos(a)+UP*sin(a)
			var nxt := X*cos(b)+UP*sin(b)
			shaft(center+dir*1.9,center+nxt*1.9,0.115,0.115,trim,0.8)
			if kind==2:
				tri(center,center+dir*1.73,center+nxt*1.73,Color("271838"))
				shaft(center+dir*2,center+dir*(2.43+0.55*(i%2)),0.13,0,glow,1)
			else:
				tri(center+Z*0.75,center+dir,center+nxt,glow.lightened(i*0.13),0.45)


func garden() -> void:
	var leaf: Color = [Color("83419b"),Color("188d91"),Color("b83f42")][kind]
	for i in 64:
		var a := TAU*i/64
		var b := a+0.091
		var r := rng.randf_range(4.0,4.24)
		var y := UP*rng.randf_range(0.018,0.055)
		if i%7!=2:
			quad(y+ray(a)*r,y+ray(b)*r,y+ray(b)*4.89,y+ray(a)*4.89,stone.lightened(rng.randf()*0.25))
		quad(UP*0.072+ray(a)*4.42,UP*0.072+ray(b)*4.42,UP*0.072+ray(b)*4.51,UP*0.072+ray(a)*4.51,glow,0.88)
		if i%4==0:
			var p := ray(a)*4.46+UP*0.08
			quad(p+ray(a)*0.45,p+ray(a+PI/2)*0.18,p-ray(a)*0.45,p-ray(a+PI/2)*0.18,trim,0.6)
		if absf(cos(a))<0.42:
			continue
		# Fractured outer paving and moss-covered fallen blocks.
		if i%3==0:
			var block := ray(a)*rng.randf_range(6.6,7.65)
			shaft(block-UP*0.08,block+UP*rng.randf_range(0.13,0.36),0.73,0.56,stone.lightened(0.21),0,4)
		var root := ray(a)*rng.randf_range(5.1,7.8)
		for j in 7:
			var dir := ray(j*TAU/7+a)
			var mid := root+dir*0.36+UP*0.34
			var tip := root+dir*rng.randf_range(0.48,1.0)+UP*rng.randf_range(0.25,1.16)
			var edge := dir.cross(UP)*0.14
			quad(root,mid-edge,tip,mid+edge,leaf.lightened(rng.randf()*0.23))
			tri(mid+edge,tip,mid+UP*0.04,glow,0.42)
		if kind==0:
			shaft(root,root+UP*rng.randf_range(0.9,2.1)+ray(a)*0.36,0.26,0,glow,0.43)
		else:
			var bud := root+UP*rng.randf_range(0.62,1.31)
			shaft(root,bud,0.035,0.024,leaf)
			for j in 6:
				var spread := ray(j*TAU/6)
				var petal := bud+spread*0.24
				var edge := spread.cross(UP)*0.14
				quad(bud,petal-edge,petal+spread*0.18+UP*0.18,petal+edge,glow,0.95)
			shaft(bud,bud+UP*0.24,0.13,0,Color.WHITE,1)

func build(map: Node3D) -> void:
	rng.seed = 827
	for key in HOMES:
		origin = HOMES[key]
		stone = [Color("494165"),Color("275562"),Color("dda976")][kind]
		trim = [Color("ebb4ff"),Color("efa959"),Color("ffba36")][kind]
		glow = [Color("ca55ff"),Color("49faff"),Color("ff882d")][kind]
		st = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		crown()
		garden()
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/sanctum.gdshader")
		st.set_material(mat)
		st.index()
		var court := MeshInstance3D.new()
		court.mesh = st.commit()
		court.name = key+"_court"
		court.position = origin
		court.visibility_range_end = 52
		court.visibility_range_end_margin = 3
		map.add_child(court)
		var motes := MultiMeshInstance3D.new()
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		var plane := QuadMesh.new()
		var dust := ShaderMaterial.new()
		dust.shader = preload("res://shaders/sanctum_motes.gdshader")
		dust.set_shader_parameter("tint",glow)
		dust.set_shader_parameter("style",float(kind))
		plane.material = dust
		batch.mesh = plane
		batch.instance_count = 96
		for i in batch.instance_count:
			var p := ray(rng.randf()*TAU)*rng.randf_range(2.4,7.0)
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,p))
			batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
		batch.custom_aabb = AABB(Vector3(-10,-1,-10),Vector3(20,9,20))
		motes.multimesh = batch
		motes.visibility_range_end = 35
		motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		court.add_child(motes)
		kind += 1
	map._make_body(walls,"Solid_SanctumPillars",map.layer_solid)

