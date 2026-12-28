extends Node3D
## Base for a monster's own attack effects, attached as `spell_fx` by
## monster_strike.gd. Subclasses draw from sample() as a function of the clock.
var strike
var rig: Skeleton3D
@onready var settings := get_node("/root/Controls")
var dust := MultiMesh.new()
var flares := MultiMesh.new()
var puffs := 0
var flare_count := 0
var light := OmniLight3D.new()

func prepare(max_flares: int, max_puffs: int) -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	_batch(dust,preload("res://shaders/maw_dust.gdshader"),max_puffs)
	_batch(flares,preload("res://shaders/prismarch_glare.gdshader"),max_flares)
	light.omni_range = 5.
	light.light_energy = 0.
	add_child(light)

func _batch(batch: MultiMesh, shader: Shader, count: int) -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*(1. if batch == flares else 2.)
	quad.material = ShaderMaterial.new()
	quad.material.shader = shader
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_colors = true
	batch.mesh = quad
	batch.instance_count = count
	batch.visible_instance_count = 0
	batch.custom_aabb = AABB(Vector3(-5,-2,-5),Vector3(10,8,16))
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)

func clear() -> void:
	puffs = 0
	flare_count = 0

func show_batches() -> void:
	dust.visible_instance_count = puffs
	flares.visible_instance_count = flare_count

func impact(_nova: bool) -> void:
	pass

func _glow(point: Vector3, size: float, hue: Color, power: float) -> void:
	if power < .01 or flare_count >= flares.instance_count:
		return
	flares.set_instance_transform(flare_count,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*size),point))
	flares.set_instance_color(flare_count,Color(hue,power))
	flare_count += 1

func _puff(point: Vector3, size: float, power: float, hue: Color) -> void:
	if power < .01 or puffs >= dust.instance_count:
		return
	dust.set_instance_transform(puffs,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*size),point))
	dust.set_instance_color(puffs,Color(hue,power))
	puffs += 1

## A bone's origin in strike space.
func _joint(bone: int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(bone).origin))

## A point fixed to a bone, in strike space.
func _point(bone: int, offset: Vector3) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(bone)*offset))
