extends RefCounted
## One reversible draw for the two hands. The equipment itself stays on its
## existing holders, including glow, particles and the original combat grip.
const STOW_TIME := .72
const DRAW_TIME := .52

var safe := false
var initialized := false
var progress := 0.0 # 0 in hand, 1 on back
var weapon := 0.0
var shield := 0.0
var _ready_left := 0.0
var _layout := {}
var _point := Vector2.INF
var _inside := false

# Remote players report positions, not individual safe flags. Only repeat
# the polygon tests after movement or a replacement server layout.
func follow_zone(area: Dictionary, position: Vector3) -> void:
	var point := Vector2(position.x,position.z)
	if not is_same(area,_layout) or point != _point:
		_layout = area
		_point = point
		_inside = preload("res://scripts/safe_zone_border.gd").contains(area,point)
	set_safe(_inside)


func set_safe(value: bool) -> void:
	safe = value
	if not initialized:
		# Newly visible players are already in their stance.
		progress = float(safe)
		initialized = true

func advance(actor: CharacterBody3D, delta: float) -> void:
	# A cast, a gathering stroke or a shield reaction must own its first
	# frame, even when it arrives partway through a draw. Keep the hands
	# ready between consecutive strokes or observed duel attacks.
	if actor._attacking or actor.shield_motion.action != "" or actor.gather_rig.weight > 0.:
		_ready_left = 1.6
		progress = 0.
	else:
		_ready_left = maxf(0.,_ready_left-delta)
		var stowing := safe and _ready_left <= 0.
		progress = move_toward(progress,float(stowing),delta/(STOW_TIME if stowing else DRAW_TIME))
	weapon = clampf((progress-.10)/.90,0.,1.)
	shield = clampf(progress/.90,0.,1.)

## Body axes in Spine2 space. Right shoulder is -X, back is -Z. Show the
## broad face of the steel. Tools are authored across X instead of Z.
static func mount(gear: Dictionary, key: String, guard: bool) -> Transform3D:
	var back: String = gear.get("back",[""])[0]
	var wings := back.begins_with("relic_")
	var paired := gear.has("off_hand") and gear.has("main_hand")
	var depth := .20 if back.is_empty() else (.46 if wings else .265)
	if guard:
		var tall := key in ["tower_shield","kite_shield"]
		var offset := (.055 if wings else .17) if paired else 0.
		var tilt := -.14 if paired and tall and not wings else 0.
		return Transform3D(Basis(Vector3.RIGHT,-.08 if wings else .16)*Basis(Vector3.BACK,tilt),
			Vector3(offset,-.28 if wings else (-.21 if tall else -.135),-depth-(.105 if paired else 0.)))
	var grip := Vector2(.18,-.39)
	var angle := .82
	var roll := PI*.5
	match key:
		"great_bow","recurve_bow":
			grip = Vector2(-.025,-.09)
			angle = .73
		"long_spear","trident":
			grip = Vector2(.27,-.44)
			angle = .88
		"curse_staff","loop_staff","s_staff","scythe":
			grip = Vector2(.20,-.35)
			angle = .72 if key=="scythe" else .80
		"flail","mace","waraxe":
			grip = Vector2(.11,-.29)
			angle = .95
		"pickaxe","woodcutting_axe":
			roll = PI
			grip = Vector2(.18,-.35)
	if paired:
		grip.x -= .145
		grip.y += .065
	if wings:
		# Keep the luminous tip between the beating wing roots.
		angle *= .34
		grip.x = -.025 if paired else .05
		grip.y += .15
		if key == "scythe":
			roll = -PI*.5
	var basis := Basis(Vector3.RIGHT,-.26 if wings else (.14 if back=="cape" else 0.))*Basis(Vector3.BACK,angle)*Basis(Vector3.UP,roll)
	return Transform3D(basis,Vector3(grip.x,grip.y,-depth))
