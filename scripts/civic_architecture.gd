extends "res://scripts/workshop_mesh.gd"
## Permanent bank frontage shares the host building's cutaway. The auction
## booth travels with its officer. Each is a single vertex-painted mesh.
const GOLD := "ffbf42"
const INK := "211829"
const CREAM := "fff0ba"
const BLUE := "104353"
const FACE := Vector3(PI/2,0,0)

func _disc(p: Vector3, r: float, color: String) -> void:
	_piece(p,Vector3(2*r,.06,2*r),color,FACE,true)

func _band(p: Vector3, r: float, h: float, color: String) -> void:
	_piece(p,Vector3(2*r,h,2*r),color,Vector3.ZERO,true)

# Ribbed copper or glazed tile over a polygonal drum.
func _spire(p: Vector3, r: float, desert: bool) -> void:
	var profile := [Vector2(1.05,0),Vector2(.75,.24),Vector2(.42,.93),Vector2(.06,1.8)]
	if desert:
		profile = [Vector2(.96,0),Vector2(1,.26),Vector2(.91,.53),Vector2(.68,.75),Vector2(.39,.91),Vector2(.06,1.08)]
	_band(p,r*1.07,.15,GOLD)
	for i in profile.size()-1:
		var low: Vector2 = profile[i]*r
		var high: Vector2 = profile[i+1]*r
		for j in 16:
			var a := Vector3.RIGHT.rotated(Vector3.UP,TAU*j/16)
			var b := Vector3.RIGHT.rotated(Vector3.UP,TAU*(j+1)/16)
			var u := p+a*low.x+Vector3.UP*low.y
			var v := p+b*low.x+Vector3.UP*low.y
			var w := p+b*high.x+Vector3.UP*high.y
			var t := p+a*high.x+Vector3.UP*high.y
			var normal := (v-u).cross(t-u).normalized()
			for q in [u,t,v,v,t,w]:
				batch.set_normal(normal)
				batch.set_color(Color("087c93" if desert else "256367").lightened(.025*(j%3)))
				batch.add_vertex(q)
			if j%2==0:
				var rot := Vector3.UP*TAU*j/16
				rot.z = atan2(low.x-high.x,high.y-low.y)
				_piece((u+t)/2,Vector3(.048,(t-u).length()+.018,.048),GOLD,rot)
	var tip: Vector3 = p+Vector3.UP*profile[-1].y*r
	_band(tip,.071,.68,GOLD)
	_band(tip+Vector3.UP*.19,.14,.13,GOLD)

func bank(parent: Node3D, source: MeshInstance3D, desert: bool) -> void:
	var facade := _bazaar_bank(parent) if desert else _crown_vault(parent)
	if source:
		facade.layers = source.layers
		if not source.has_meta(&"obstruction_trim"):
			source.set_meta(&"obstruction_trim",[])
		source.get_meta(&"obstruction_trim").append(facade)

# Alpha tags the finishes in crown_vault.gdshader. Keep the entrance, stair
# and metalwork in one draw and cut them away together with the tiled house.
const MARBLE := "dbd3bc40"
const SHADE := "82756540"
const BRONZE := "cc8635"
const GRILLE := "24212a"

func _crown_vault(parent: Node3D) -> MeshInstance3D:
	# Deep mortar joints, alternating bond, timber still visible at the eaves.
	_piece(Vector3(0,1.63,-.035),Vector3(5.18,3.26,.332),"48393380")
	for row in 9:
		var y := .18+row*.36
		for i in range(-3,4):
			var left := maxf(-2.61,(i-.5*(row%2))*.89)
			var right := minf(2.61,(i+1-.5*(row%2))*.89)
			if right<=left:
				continue
			var color: String = ["99897a80","92837480","b09e8b80","a5918280"][(i+7+row*3)%4]
			_piece(Vector3((left+right)*.5,y,.04),Vector3(right-left-.024,.334,.21),color)
	for h in [.18,3.23]:
		_piece(Vector3(0,h,.12),Vector3(5.31,.22,.33),SHADE)
		_piece(Vector3(0,h+.094,.13),Vector3(5.37,.056,.38),MARBLE)
	# Broad stairs with projecting bullnose edges and bronze inlay.
	for i in 3:
		var depth := 1.26-.29*i
		var width := 3.78-.32*i
		var h := .08+.16*i
		_piece(Vector3(0,h,depth*.5),Vector3(width,.16,depth),SHADE)
		_piece(Vector3(0,h+.064,depth*.5),Vector3(width+.06,.05,depth+.065),MARBLE)
		_piece(Vector3(0,h+.023,depth+.005),Vector3(width-.08,.027,.018),BRONZE)
	# Recessed arched door with oak panels behind the iron bars.
	_piece(Vector3(0,1.42,.165),Vector3(2.08,1.94,.09),GRILLE)
	_disc(Vector3(0,2.18,.18),1.04,GRILLE)
	for side in [-1,1]:
		for i in 5:
			var x: float = side*(.105+i*.198)
			var top := 2.16+sqrt(1.0-x*x)
			_piece(Vector3(x,(top+.48)*.5,.213),Vector3(.19,top-.48,.05),"603020" if i%2 else "733b24")
			_piece(Vector3(x,(top+.48)*.5,.279),Vector3(.066,top-.48,.078),GRILLE)
			_piece(Vector3(x-.023,(top+.48)*.5,.32),Vector3(.013,top-.48,.012),"746656")
			for h in [.69,1.59,2.28]:
				_disc(Vector3(x,h,.364),.032,BRONZE)
		for h in [.69,1.59,2.28]:
			_piece(Vector3(.5*side,h,.311),Vector3(.98,.118,.074),GRILLE)
		var base := Vector3(1.233*side,0,.32)
		_band(base+Vector3.UP*1.35,.174,1.76,MARBLE)
		for i in 9:
			var a := PI*i/8
			_band(base+Vector3(.164*cos(a),1.36,.164*sin(a)),.026,1.28,SHADE)
		for h in [.565,2.154]:
			_piece(base+Vector3.UP*h,Vector3(.55,.17,.55),MARBLE)
			var inset := .14 if h<1. else -.14
			_band(base+Vector3.UP*(h+inset),.239,.104,SHADE)
			_band(base+Vector3.UP*(h+inset*1.46),.211,.045,BRONZE)
		# Wall lanterns hang from wrought brackets on each wing.
		var hook := Vector3(2.056*side,1.89,.44)
		_piece(hook+Vector3(0,.62,-.13),Vector3(.063,.075,.52),GRILLE)
		_band(hook+Vector3.UP*.46,.033,.31,GRILLE)
		_band(hook,.148,.408,"ffad35c0")
		for h in [-.246,.246]:
			_band(hook+Vector3.UP*h,.205,.083,GRILLE)
			_band(hook+Vector3.UP*h*1.28,.116,.067,BRONZE)
		for i in 6:
			_band(hook+Vector3.BACK.rotated(Vector3.UP,TAU*i/6)*.149,.02,.435,GRILLE)
	# Individual arch stones, a projecting keystone and the banker's seal.
	for i in 17:
		var a := PI*i/16
		var p := Vector3(1.21*cos(a),2.16+1.21*sin(a),.31)
		_piece(p,Vector3(.4,.226,.389),MARBLE if i%3 else SHADE,Vector3(0,0,a))
	_piece(Vector3(0,3.35,.38),Vector3(.36,.52,.52),MARBLE)
	_disc(Vector3(0,3.29,.685),.438,BRONZE)
	_disc(Vector3(0,3.29,.725),.374,"153432")
	_disc(Vector3(0,3.355,.765),.139,GOLD)
	_piece(Vector3(0,3.195,.765),Vector3(.119,.256,.065),GOLD)
	# Two hanging brass ring pulls sit proud of the iron crossbar.
	for side in [-1,1]:
		var pin := Vector3(side*.297,1.59,.41)
		_piece(pin,Vector3(.21,.21,.062),BRONZE,Vector3(0,0,PI/4))
		_disc(pin+Vector3.BACK*.057,.062,GOLD)
		for j in 12:
			var a := TAU*j/12
			var p := pin+Vector3(.122*cos(a),.122*sin(a)-.122,.044)
			_piece(p,Vector3(.038,.071,.044),GOLD,Vector3(0,0,a))
	var facade := _finish(parent,Vector3(-14.87,0,-2.49),"GildedVault")
	facade.rotation.y = -.01815
	var finish := ShaderMaterial.new()
	finish.shader = preload("res://shaders/crown_vault.gdshader")
	finish.set_shader_parameter("grain",preload("res://assets/worlds/island/vapor.png"))
	facade.material_override = finish
	return facade

func _bazaar_bank(parent: Node3D) -> MeshInstance3D:
	var stone := "da9b61"
	var edge := "ffda88"
	var enamel := "113869"
	var width := 7.8
	# Staggered ashlar, recessed casements and a riveted double door.
	for j in 9:
		var n := 8+j%2
		var span := width/n
		for i in n:
			_piece(Vector3((i+.5)*span-width*.5,.2+j*.39,0),Vector3(span-.016,.379,.44),
				Color(stone).darkened(.038*((i*7+j)%4)).to_html(false))
	for side in [-1,1]:
		var x: float = side*2.55
		_piece(Vector3(x,1.84,.30),Vector3(1.28,1.82,.15),enamel)
		_piece(Vector3(x,1.84,.39),Vector3(.92,1.51,.06),"ffad43")
		for k in range(-2,3):
			_piece(Vector3(x+k*.21,1.84,.45),Vector3(.062,1.61,.062),INK)
		for h in [1.01,1.71,2.69]:
			_piece(Vector3(x,h,.45),Vector3(1.29,.089,.16),GOLD if h!=1.71 else IRON)
		var foot := Vector3(side*1.48,0,.32)
		_band(foot+Vector3.UP*1.8,.24,3.55,edge)
		for h in [.26,.63,2.95,3.18,3.43]:
			_band(foot+Vector3.UP*h,.346,.15,enamel if h==.26 or h==3.18 else GOLD)
		_piece(Vector3(.56*side,1.51,.29),Vector3(1.106,3.02,.18),INK)
		for i in 4:
			_piece(Vector3(side*(.15+.27*i),1.49,.4),Vector3(.253,2.94,.04),BLUE)
		for h in [.32,1.04,2.33,2.86]:
			_piece(Vector3(.57*side,h,.437),Vector3(1.11,.105,.061),IRON)
			for i in 4:
				_disc(Vector3(side*(.15+.27*i),h,.484),.037,GOLD)
		var tower := Vector3(side*3.46,0,-.47)
		_band(tower+Vector3.UP*2.28,.78,4.56,stone)
		for h in [.3,.64,3.32,4.1,4.41]:
			_band(tower+Vector3.UP*h,.83,.15,GOLD if h==4.41 or h==.64 else enamel)
		_spire(tower+Vector3.UP*4.6,.93,true)
	# The terrace sits below the parapet. Seat the dome on a banded drum.
	var hub := Vector3(0,7.46,-3.96)
	_band(hub+Vector3.UP*.98,2.4,1.96,stone)
	for height in [.14, .44, 1.68, 1.86]:
		_band(hub+Vector3.UP*height,2.52,.13,enamel if height < 1.8 else GOLD)
	for i in 12:
		var a := TAU*(i+.5)/12
		var p := hub+Vector3.UP*1.04+Vector3.BACK.rotated(Vector3.UP,a)*2.34
		_piece(p,Vector3(.58,.98,.12),enamel,Vector3.UP*a)
		_piece(p,Vector3(.21,.76,.14),GOLD,Vector3.UP*a)
	_spire(hub+Vector3.UP*1.97,2.45,true)
	_piece(Vector3(0,3.57,.14),Vector3(width,.29,.84),enamel)
	_piece(Vector3(0,3.74,.22),Vector3(width,.075,.85),GOLD)
	# Coin seal and keyhole, large enough to read from the gameplay camera.
	for i in 17:
		var t := PI*i/16
		_piece(Vector3(1.46*cos(t),3.45+1.46*sin(t),.4),Vector3(.44,.286,.58),edge if i%2 else GOLD,Vector3(0,0,t))
	for h in [1.6,3.86]:
		var radius := .81 if h>3 else .57
		_disc(Vector3(0,h,.71),radius,GOLD)
		_disc(Vector3(0,h,.76),radius*.86,enamel)
		_disc(Vector3(0,h+.14,.81),radius*.34,GOLD)
		_piece(Vector3(0,h-.19,.81),Vector3(.18,.48,.07),GOLD)
	var facade := _finish(parent,Vector3(-22.03,0,-6),"GildedVault")
	facade.rotation.y = -PI/2
	return facade

func stall(parent: Node3D, desert: bool) -> void:
	var cloth := "a31050" if desert else "4a1f72"
	var accent := "008994" if desert else "b52347"
	# Set the canopy back so the customer's view of the merchant stays open.
	for side in [-1,1]:
		var x: float = side*1.57
		_piece(Vector3(x,1.43,-.44),Vector3(.14,2.86,.14),DARK)
		for h in [.2,.88,2.24,2.76]:
			_band(Vector3(x,h,-.44),.136,.119,GOLD)
		_spire(Vector3(x,2.88,-.44),.21,desert)
		var tray := Vector3(side*1.15,.42,.18)
		_piece(tray,Vector3(.77,.78,.85),DARK)
		_piece(tray+Vector3.UP*.42,Vector3(.81,.08,.91),GOLD)
		_piece(tray+Vector3.UP*.47,Vector3(.77,.04,.86),cloth)
		for i in 3:
			for j in 3:
				var p := tray+Vector3((i-1)*.211,.5,(j-1)*.23)
				var h := .052+.038*((i*3+j*5)%6)
				_band(p+Vector3.UP*h/2,.095,h,GOLD if side>0 else ["04d4c3","f34662","815ee5"][(i+j)%3])
				_band(p+Vector3.UP*h,.061,.019,CREAM)
		_piece(Vector3(x,2.16,-.18),Vector3(.094,.66,.094),GOLD)
		_band(Vector3(x,1.83,-.18),.154,.28,"ffb43c")
		for h in [1.67,1.99]:
			_band(Vector3(x,h,-.18),.178,.067,INK)
	_piece(Vector3(0,2.47,-.39),Vector3(3.43,.144,.158),DARK)
	for i in range(-5,6):
		var x := i*.318
		var h := 2.96-.098*absi(i)
		var stripe := cloth if i%2 else accent
		_piece(Vector3(x,h,-.64),Vector3(.337,.091,1.36),stripe,Vector3(.19,0,-signi(i)*.29))
		_piece(Vector3(x,h-.16,.015),Vector3(.326,.094,.1),GOLD)
		_piece(Vector3(x,h-.26,.033),Vector3(.232,.232,.053),stripe,Vector3(0,0,PI/4))
		_disc(Vector3(x,h-.356,.07),.036,GOLD)
	_disc(Vector3(0,2.94,.08),.345,GOLD)
	_disc(Vector3(0,2.94,.14),.29,INK)
	_piece(Vector3(0,2.959,.2),Vector3(.083,.403,.061),GOLD,Vector3(0,0,-.64))
	_piece(Vector3(-.085,3.064,.2),Vector3(.31,.155,.086),GOLD,Vector3(0,0,-.64))
	var booth := _finish(parent,Vector3.ZERO,"SilkExchange")
	if not desert:
		booth.material_override.albedo_color = Color(.78,.76,.72)
