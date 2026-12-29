extends Node
## Red silhouette on monsters that stand behind trees, buildings and hills.
## The passes ride on the overlay slot of each body, so nothing is skinned twice.
const Feel := preload("res://scripts/combat_feel.gd")
## Same reach as the names and health bars over monsters.
const REACH := 18.0
const EVERY := 0.1

var combat: Node3D
var worn := {} # Mesh to the material we hung on it or behind its overlay.
var _left := 0.0
static var _mark: ShaderMaterial
static var _glows := {} # Slack in metres to its chain of passes.

static func _pass(file: String, order: int) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/hidden_monster_%s.gdshader" % file)
	mat.render_priority = order
	return mat

## Every body marks where it is visible before any silhouette is drawn.
static func mark() -> ShaderMaterial:
	if not _mark:
		_mark = _pass("mark",40)
	return _mark

## A wide body overlaps itself, so it needs cover further in front of it.
static func glow(actor: PopulationActor) -> ShaderMaterial:
	var slack := clampf(ceilf(actor.body_radius*2.),1.,6.)
	if not _glows.has(slack):
		var chain := _pass("mark",40)
		chain.next_pass = _pass("fill",41)
		chain.next_pass.next_pass = _pass("edge",42)
		chain.next_pass.set_shader_parameter("slack",slack*.8)
		chain.next_pass.next_pass.set_shader_parameter("slack",slack*.8)
		_glows[slack] = chain
	return _glows[slack]

func _process(delta: float) -> void:
	_left -= delta
	if _left > 0.0:
		return
	_left = EVERY
	refresh()

func refresh() -> void:
	var wanted := {}
	var here: Vector3 = combat.player.global_position
	for actor in get_tree().get_nodes_in_group("island_enemies"):
		if actor is PopulationActor and not actor.chest and actor.targetable() and actor.global_position.distance_squared_to(here) < REACH*REACH:
			_collect(actor,glow(actor),wanted)
	if not wanted.is_empty(): # Nobody needs marking while nothing can glow.
		_collect(combat.player,mark(),wanted)
		var net = combat.player.network
		if net:
			for peer in net.peers.values():
				if is_instance_valid(peer) and peer.is_visible_in_tree():
					_collect(peer,mark(),wanted)
	for part in worn.keys():
		if not is_instance_valid(part):
			worn.erase(part)
		elif wanted.get(part) != worn[part]:
			_take_off(part)
	for part in wanted:
		_put_on(part,wanted[part])

func _collect(actor: Node, mat: ShaderMaterial, into: Dictionary) -> void:
	var model = actor.get("_model")
	if not model is Node3D or actor.has_meta("veiled"):
		return
	for part: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		if not part.has_meta("target_outline") and Feel._solid(part):
			into[part] = mat

## Behind a rim, hit flash or other overlay when there is one.
func _put_on(part: MeshInstance3D, mat: ShaderMaterial) -> void:
	var over := part.material_overlay
	if over == null:
		part.material_overlay = mat
	elif over != mat and over.next_pass == null:
		over.next_pass = mat
	worn[part] = mat

func _take_off(part: MeshInstance3D) -> void:
	var over := part.material_overlay
	if over == worn[part]:
		part.material_overlay = null
	elif over and over.next_pass == worn[part]:
		over.next_pass = null
	worn.erase(part)

func _exit_tree() -> void:
	for part in worn.keys():
		if is_instance_valid(part):
			_take_off(part)
		else:
			worn.erase(part)
