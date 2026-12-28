extends "res://scripts/energy_fx.gd"
## Toolbox for the attacks in scripts/moves. Each monster there draws its two attacks
## from main() and power() as a function of the clock: `p` is the windup, 0 to 1, and
## `s` the seconds since the damage tick. Presentation only.
##
## Everything is in strike space: +Z towards the victim, who stands at `ground`.
const LINE := .62 # The shared shards brighten their colours by the inverse.
var discs := MultiMesh.new()
var columns := MultiMesh.new()
var disc_count := 0
var column_count := 0
var strips := ArrayMesh.new()
var strip_node := MeshInstance3D.new()
var strip_mat := ShaderMaterial.new()
var solids := {}
var counts := {}
var looks := {}
var faces := 0. # How the model stands when nothing turns it.
var tint: Array[Color] = []
var clock := 0. # Seconds since the windup began.
var _verts := PackedVector3Array()
var _uvs := PackedVector2Array()
var _info := PackedVector2Array()
var _cols := PackedColorArray()

func _ready() -> void:
	prepare(20,24)
	prepare_energy(12,4)
	ball.hide()
	halo.hide()
	var flat := PlaneMesh.new()
	flat.size = Vector2.ONE*2.
	_group(discs,flat,_shader("fx_disc"),18)
	var tube := CylinderMesh.new()
	tube.top_radius = 1.
	tube.bottom_radius = 1.
	tube.height = 1.
	tube.cap_top = false
	tube.cap_bottom = false
	tube.radial_segments = 28
	tube.rings = 14
	var upright := _lifted(tube)
	_group(columns,upright,_shader("fx_column"),6)
	strip_mat.shader = preload("res://shaders/fx_ribbon.gdshader")
	strip_node.mesh = strips
	strip_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(strip_node)
	palette([strike.move[1],strike.move[2],strike.move[1]])
	faces = strike.actor._model.rotation.y
	setup()

func setup() -> void:
	pass

func main(_p: float, _s: float, _ground: Vector3) -> void:
	pass

func power(_p: float, _s: float, _ground: Vector3) -> void:
	pass

func palette(colors: Array) -> void:
	hues = colors
	tint.clear()
	for c in colors:
		tint.append(Color(c))
	for mat in [core,shell]:
		mat.set_shader_parameter("tone",tint[0])
		mat.set_shader_parameter("edge",tint[1])

func _shader(name: String) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/"+name+".gdshader")
	return mat

## The same mesh standing on its base.
static func _lifted(shape: PrimitiveMesh) -> ArrayMesh:
	var arrays := shape.get_mesh_arrays()
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	for i in verts.size():
		verts[i].y += .5
	arrays[Mesh.ARRAY_VERTEX] = verts
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	return mesh

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	disc_count = 0
	column_count = 0
	for key in counts:
		counts[key] = 0
	for node: Node3D in ghosts:
		node.hide()
	_verts.clear()
	_uvs.clear()
	_info.clear()
	_cols.clear()
	ball.hide()
	halo.hide()
	var s := _since(r)
	clock = p*strike.impact_seconds()+s
	light.light_color = tint[0]
	strike.seal.hide() # These attacks draw their own markings.
	if strike.role == "charge":
		power(p,s,ground)
	else:
		main(p,s,ground)
	discs.visible_instance_count = disc_count
	columns.visible_instance_count = column_count
	for key in solids:
		solids[key].visible_instance_count = counts[key]
	strips.clear_surfaces()
	if not _verts.is_empty():
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = _verts
		arrays[Mesh.ARRAY_TEX_UV] = _uvs
		arrays[Mesh.ARRAY_TEX_UV2] = _info
		arrays[Mesh.ARRAY_COLOR] = _cols
		strips.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		strips.surface_set_material(0,strip_mat)
	show_energy()

## Shards, meshes and ribbon pieces on screen this frame.
func drawn() -> int:
	var total: int = strike.used+flare_count+puffs+disc_count+column_count+_verts.size()/6
	for key in counts:
		total += counts[key]
	return total

func rest() -> void:
	super()
	strike.actor._model.rotation.y = faces
	for node: Node3D in ghosts:
		node.hide()
	strike.actor._model.visible = true

# Shapes -------------------------------------------------------------------------

## Registers a mesh to draw many times. `look`: "gem", "rock" or "ghost".
func solid(key: String, mesh: Mesh, count: int, look := "gem", glow := .35) -> void:
	var mat: Material
	if look == "ghost":
		mat = _shader("fx_ghost")
	else:
		var gem := _gem(tint[0],glow)
		gem.metallic_specular = .5
		gem.roughness = .3
		gem.rim = .4
		if look == "rock":
			gem.roughness = .85
			gem.rim_enabled = false
			gem.metallic_specular = .3
			gem.emission_enabled = glow > .35
		mat = gem
	var batch := MultiMesh.new()
	_group(batch,mesh,mat,count)
	solids[key] = batch
	counts[key] = 0
	looks[key] = look

func put(key: String, at: Vector3, facing: Basis, size, hue: Color) -> void:
	var i: int = counts[key]
	var batch: MultiMesh = solids[key]
	var big: Vector3 = size if size is Vector3 else Vector3.ONE*size
	if i >= batch.instance_count or minf(big.x,minf(big.y,big.z)) < .002:
		return
	batch.set_instance_transform(i,Transform3D(facing*Basis.from_scale(big),at))
	# Daylight on a solid would wash its colour out.
	batch.set_instance_color(i,hue.srgb_to_linear() if looks[key] == "ghost" else Color(hue.darkened(.42 if looks[key] == "gem" else .3),hue.a))
	counts[key] = i+1

const FLAT := Basis.IDENTITY
## Flat magic, see fx_disc.gdshader. `facing` turns the ground plane (+Y is its normal).
func disc(kind: int, at: Vector3, size: float, hue: Color, strength: float, turn := 0., detail := 0., facing := FLAT, seed := 0.) -> void:
	if disc_count >= discs.instance_count or strength < .01 or size < .01:
		return
	discs.set_instance_transform(disc_count,Transform3D(facing*Basis.from_scale(Vector3(size,1.,size)),at))
	discs.set_instance_color(disc_count,Color(hue.srgb_to_linear(),strength))
	discs.set_instance_custom_data(disc_count,Color(kind,turn,detail,seed))
	disc_count += 1

## Ground plane stood up so that it faces along `way`.
static func facing(way: Vector3, spin := 0.) -> Basis:
	return _along(way,spin)

func column(at: Vector3, wide: float, tall: float, hue: Color, strength: float, kind := 0, foot := .7, wobble := 0., speed := 1.) -> void:
	if column_count >= columns.instance_count or strength < .01 or wide < .01 or tall < .01:
		return
	columns.set_instance_transform(column_count,Transform3D(Basis.from_scale(Vector3(wide,tall,wide)),at))
	columns.set_instance_color(column_count,Color(hue.srgb_to_linear(),strength))
	columns.set_instance_custom_data(column_count,Color(foot,clock*speed*3.+column_count*2.3,wobble,kind))
	column_count += 1

## A strip through the points; the first is its leading end. `kind`: 0 energy, 1 flame,
## 2 cloth, 3 water. `taper`: 0 none, 1 both ends, 2 the far end. It faces the camera
## unless `wide` gives the direction of its width.
func ribbon(points: Array, width: float, hue: Color, strength := 1., kind := 0, taper := 1, wide := Vector3.ZERO) -> void:
	if points.size() < 2 or strength < .01:
		return
	var eye := Vector3(0,30,20)
	var camera := get_viewport().get_camera_3d()
	if camera:
		eye = to_local(camera.global_position)
	var tone := Color(hue.srgb_to_linear(),strength)
	var last := points.size()-1
	var before: Array = []
	for i in points.size():
		var here: Vector3 = points[i]
		var along: Vector3 = points[mini(i+1,last)]-points[maxi(i-1,0)]
		var side := wide.normalized() if wide != Vector3.ZERO else along.cross(eye-here).normalized()
		var u := float(i)/last
		var fit := 1.
		if taper == 1:
			fit = sin(PI*clampf(u*.94+.03,0.,1.))
		elif taper == 2:
			fit = smoothstep(0.,.06,u)*(1.-pow(u,1.4))
		var now := [here-side*width*fit,here+side*width*fit,u]
		if i > 0:
			for k in [[before,0],[before,1],[now,0],[now,0],[before,1],[now,1]]:
				_verts.append(k[0][k[1]])
				_uvs.append(Vector2(k[0][2],k[1]))
				_info.append(Vector2(kind,points[0].x*7.+width*31.))
				_cols.append(tone)
		before = now

## Points on a circle around `centre`, swept from angle a to b in the plane x, y.
static func arc(centre: Vector3, x: Vector3, y: Vector3, a: float, b: float, count := 14) -> Array:
	var out := []
	for i in count:
		var t := lerpf(a,b,i/(count-1.))
		out.append(centre+x*cos(t)+y*sin(t))
	return out

var ghosts: Array[Node3D] = []
var ghost_mats: Array[ShaderMaterial] = []
## Ghostly copies of the monster itself, in whatever pose it holds.
func ghostly(count: int) -> void:
	for i in count:
		var mat := _shader("fx_echo")
		var group := Node3D.new()
		add_child(group)
		for own: MeshInstance3D in rig.find_children("*","MeshInstance3D",true,false):
			var copy := MeshInstance3D.new()
			copy.mesh = own.mesh
			copy.skin = own.skin
			copy.set_meta("own",own)
			for k in copy.mesh.get_surface_count():
				copy.set_surface_override_material(k,mat)
			copy.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			copy.extra_cull_margin = 6.
			group.add_child(copy)
			copy.skeleton = copy.get_path_to(rig)
		group.hide()
		ghosts.append(group)
		ghost_mats.append(mat)

## `from` is where the copy stands in strike space: identity is the monster's own spot.
func ghost(i: int, from: Transform3D, hue: Color, strength: float) -> void:
	ghosts[i].visible = strength > .01
	ghost_mats[i].set_shader_parameter("tone",Color(hue,strength))
	var model: Node3D = strike.actor._model
	var home := Transform3D(Basis.IDENTITY,model.position-Vector3.UP*strike.actor.foot_offset)
	for copy: MeshInstance3D in ghosts[i].get_children():
		var own: MeshInstance3D = copy.get_meta("own")
		copy.transform = from*home.affine_inverse()*(global_transform.affine_inverse()*own.global_transform)

# Common moments ------------------------------------------------------------------

func hue(i: int) -> Color:
	return Color(tint[posmod(i,tint.size())]*LINE,1.)

## Specks streaming into a point while something charges.
func gather(at: Vector3, amount: float, count := 24, wide := 1.2, swirl := 2.5) -> void:
	if not settings.options.particles:
		count = mini(count,6)
	for i in count:
		var f := fposmod(clock*1.7+_chance(i,1.),1.)
		var out := Vector3(_chance(i,2.)-.5,_chance(i,3.)-.4,_chance(i,4.)-.5).normalized().rotated(Vector3.UP,f*swirl)
		var mote := at+out*(.08+wide*pow(1.-f,1.5))
		strike._line(mote,mote+out*(.07+.12*f),.03*amount*sin(PI*f),hue(i))

## Sparks thrown out by a hit. `t` runs 0 to 1.
func spray(at: Vector3, t: float, count := 28, far := 1.2, size := .045, drop := .8, up := .35, floor_y := -9.) -> void:
	if t >= 1.:
		return
	var out := 1.-pow(1.-t,2.5)
	for i in count:
		var way := Vector3(_chance(i,11.)-.5,_chance(i,12.)-.5+up,_chance(i,13.)-.5).normalized()
		var spark := at+way*(.1+far*(.4+.6*_chance(i,14.))*out)+Vector3.DOWN*drop*t*t
		spark.y = maxf(spark.y,floor_y)
		strike._line(spark-way*.26*(1.-t),spark,size*(1.-t),hue(i))

## Dust kicked up around a spot on the ground.
func dust_ring(at: Vector3, t: float, wide: float, color: Color, count := 14, strength := .5) -> void:
	if t >= 1. or t < 0. or not settings.options.particles:
		return
	var out := 1.-pow(1.-t,2.)
	for i in count:
		_puff(at+strike._rad(i*2.39996)*(.25+wide*out*(.6+.4*_chance(i,3.)))+Vector3.UP*(.1+.3*out*_chance(i,5.)),.22+.5*out,strength*pow(1.-t,1.5),color)

## Chunks that fly up, bounce once and shrink away.
func debris(key: String, at: Vector3, s: float, count: int, size := .12, pace := 1.6, up := 3.4, life := .9, colors: Array = []) -> void:
	for i in count:
		var lift := up*(.5+.6*_chance(i,21.))
		var first := 2.*lift/9.8
		var high := lift*s-4.9*s*s if s < first else maxf(0.,lift*.3*(s-first)-4.9*(s-first)*(s-first))
		var far := pace*(.4+.8*_chance(i,22.))*minf(s,first+.15)
		var a := i*2.39996+.7*_chance(i,23.)
		var fit := smoothstep(0.,.04,s)*(1.-smoothstep(life*.6,life,s))*(.5+.8*_chance(i,24.))
		var axis := Vector3(sin(i*1.3),cos(i*2.1)*.6,sin(i*3.7+1.)).normalized()
		put(key,at+Vector3(cos(a)*far,high+size*.4,sin(a)*far),Basis(axis,i+s*(6.+7.*_chance(i,25.))),size*fit,
			colors[i%colors.size()] if colors else tint[i%tint.size()])

func shine(at: Vector3, energy: float, color := Color.TRANSPARENT) -> void:
	light.position = at
	light.light_energy = energy
	if color.a > 0.:
		light.light_color = color

## The shared glowing ball, for shots.
func orb(at: Vector3, size: float, strength := 1., stretch := Vector3.ONE) -> void:
	ball.visible = strength > .01 and size > .005
	halo.visible = ball.visible
	var big := stretch*maxf(size,.001)
	ball.transform = Transform3D(Basis.from_scale(big),at)
	halo.transform = Transform3D(Basis.from_scale(big*1.42),at)
	for mat in [core,shell]:
		mat.set_shader_parameter("clock",clock)
		mat.set_shader_parameter("power",strength)

## Moves only the model: forward, up and to its left, and turns it round.
func place(along: float, lift := 0., side := 0., turned := 0.) -> void:
	strike.actor._model.rotation.y = faces+turned
	strike.actor._model.position = Vector3(side,strike.actor.foot_offset+lift,along)

## Goes to where `reach` metres from his middle touch the victim, and back again.
func lunge(p: float, s: float, reach: float, from := .6, back := .35, low := -.9, high := .9) -> void:
	var goal := clampf(strike.length_m-reach,low,high)
	var go := smoothstep(from,1.,p)
	place(lerpf(-back*smoothstep(0.,from,p)+minf(goal,0.),goal,go*go)*(1.-smoothstep(.2,.75,s)))

func bone(name: String) -> int:
	return maxi(rig.find_bone(name),rig.find_bone(name.replace(".","_")))

# Meshes ---------------------------------------------------------------------------

## A six-sided crystal along +Y, standing on the origin, one unit tall.
static func crystal(width := .2, waist := .62) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_shard(st,Vector3.UP,Vector3.ZERO,width,waist)
	return st.commit()

## A curved horn along +Y that bends towards +Z: claws, fangs, thorns.
static func horn(width := .16, bend := .45) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ring := func(j: int, i: int) -> Vector3:
		var v := j/7.
		var wide := width*(1.-pow(v,1.3))+.004
		var a := i*TAU/7.
		return Vector3(cos(a)*wide,v,sin(a)*wide+bend*v*v)
	_skin_rings(st,ring,7,7)
	return st.commit()

## Lathe around +Y. `profile` holds (radius, height) from bottom to top.
static func lathe(profile: Array, sides := 20) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ring := func(j: int, i: int) -> Vector3:
		return Vector3(cos(i*TAU/sides)*profile[j].x,profile[j].y,sin(i*TAU/sides)*profile[j].x)
	_skin_rings(st,ring,profile.size()-1,sides)
	return st.commit()

static func _skin_rings(st: SurfaceTool, ring: Callable, rows: int, sides: int) -> void:
	for j in rows:
		for i in sides:
			var a: Vector3 = ring.call(j,i)
			var b: Vector3 = ring.call(j,i+1)
			var c: Vector3 = ring.call(j+1,i)
			var d: Vector3 = ring.call(j+1,i+1)
			var mid := (a+b+c+d)*.25
			var hub := Vector3.ZERO
			for k in sides:
				hub += (ring.call(j,k)+ring.call(j+1,k))/(2.*sides)
			for tri in [[a,c,b],[b,c,d]]:
				var n: Vector3 = (tri[2]-tri[0]).cross(tri[1]-tri[0])
				if n.length_squared() < 1e-12:
					continue
				n = n.normalized()
				var order: Array = tri
				if n.dot(mid-hub) < 0.:
					n = -n
					order = [tri[0],tri[2],tri[1]]
				for v in order:
					st.set_normal(n)
					st.add_vertex(v)
