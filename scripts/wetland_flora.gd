extends Node3D
## Draws the marsh plants: models from tools/build_marsh_flora.py standing
## where tools/plant_marsh.py put them, batched by plant and by 40 m tile.
const Kit := "res://assets/worlds/wetlands/marsh_flora.glb"
const Places := "res://assets/worlds/wetlands/marsh_flora.json"
const TILE := 40.0
# These cast shadows and thin out in front of the player. The others only have
# the shade painted on the ground by tools/reedwater_fields.py.
const TALL := ["watcher","fangleaf","anemone","heartlotus","lanternpod","eyebulb","boulder"]

var _paint := ShaderMaterial.new()
var _tall := ShaderMaterial.new()
var _free := false
var _batches: Array[MultiMeshInstance3D] = []
var _player: Node3D


func _ready() -> void:
	name = "MarshFlora"
	var model := preload("res://scripts/glb_util.gd").instantiate(Kit)
	var places = JSON.parse_string(FileAccess.get_file_as_string(Places))
	if model == null or not places is Dictionary:
		push_error("Marsh plants missing")
		return
	_paint.shader = preload("res://shaders/marsh_flora.gdshader")
	_tall.shader = preload("res://shaders/marsh_flora_tall.gdshader")
	for paint in [_paint,_tall]:
		paint.set_shader_parameter("grain",load("res://assets/worlds/wetlands/reedwater_grain.png"))
	for plant: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var tiles := {}
		for row: Array in places.get(String(plant.name),[]):
			var key := Vector2i(floori(row[0]/TILE),floori(row[2]/TILE))
			if not tiles.has(key):
				tiles[key] = []
			tiles[key].append(row)
		for key in tiles:
			_batch(plant,key,tiles[key])
	model.free()


func _batch(plant: MeshInstance3D, key: Vector2i, rows: Array) -> void:
	var center := Vector3((key.x+.5)*TILE,0,(key.y+.5)*TILE)
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	# Without instance colours this renderer hands the shader black paint.
	batch.use_colors = true
	batch.use_custom_data = true
	batch.mesh = plant.mesh
	batch.instance_count = rows.size()
	for i in rows.size():
		var row: Array = rows[i]
		var turn := Basis(Vector3.UP,row[3]).scaled(Vector3.ONE*row[4])
		batch.set_instance_transform(i,Transform3D(turn,Vector3(row[0],row[1],row[2])-center))
		batch.set_instance_color(i,Color.WHITE)
		batch.set_instance_custom_data(i,Color(row[5],row[6],row[7],1))
	var node := MultiMeshInstance3D.new()
	var kind := String(plant.name).get_slice("_",0)
	node.name = "%s_%d_%d" % [plant.name,key.x,key.y]
	node.multimesh = batch
	node.material_override = _tall if kind in TALL else _paint
	node.position = center
	node.extra_cull_margin = .5
	if kind not in TALL:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if kind in ["grass","sprigs"]:
		node.add_to_group(&"wetland_extra")
	add_child(node)
	_batches.append(node)


func set_quality(mode: int, free_camera: bool) -> void:
	_free = free_camera
	for node in _batches:
		# Measured to the middle of a tile, so a tile's half diagonal is added.
		node.visibility_range_end = 0.0 if free_camera else [62.0,50.0,84.0][mode]+TILE*.71


func _process(_delta: float) -> void:
	if not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group("player")
	if _player:
		_tall.set_shader_parameter("focus",Vector3(0,-900,0) if _free else _player.global_position)
