extends RefCounted
## Model checks for shields_live.py --armor. Evaluate the actual local and
## remote scene trees on each client, including during stance and skill clips.
const Armor := preload("res://scripts/armor_workshop.gd")
const SLOTS := ["helmet","chest","legs","boots"]
var sets: Array
var current: Array

func _init(path: String) -> void:
	sets = JSON.parse_string(FileAccess.get_file_as_string(path))
	for row in sets:
		for items in row:
			for item in items:
				item[1] = int(item[1])

func replicated(actors: Array) -> bool:
	for i in actors.size():
		for j in SLOTS.size():
			if actors[i].equipment.get(SLOTS[j],[])!=current[i][j]:
				return false
	return true

func error(actors: Array) -> String:
	for i in actors.size():
		var seen := {}
		for joint in actors[i]._sk.get_children():
			var slot: String = joint.get_meta("gear_slot","")
			if slot not in SLOTS: continue
			var item: Array = current[i][SLOTS.find(slot)]
			var family: String = item[0].get_slice("_",0)
			var tier: int = item[1]
			var tag := str(i)+" "+str(item)+" "+str(joint.name)
			var piece: MeshInstance3D = joint if joint is MeshInstance3D else joint.get_child(0)
			var key := slot+"/"+str(joint.name if joint is MeshInstance3D else joint.bone_name)
			if seen.has(key): return tag+" duplicate"
			seen[key] = true
			if not piece.is_visible_in_tree() or not piece.layers: return tag+" hidden"
			var source := piece
			if slot=="helmet":
				var pattern := piece.material_overlay as ShaderMaterial
				if (pattern!=null)!=(tier>=2): return tag+" crown threshold"
				if pattern and (pattern.get_shader_parameter("family")!=Armor.FAMILY[family] or pattern.get_shader_parameter("tier")!=tier):
					return tag+" wrong crown"
				source = joint.get_node_or_null("Crest")
				if (source!=null)!=(tier>=3): return tag+" crest threshold"
			if source:
				var mat := source.get_active_material(0) as ShaderMaterial
				if not mat or mat.shader!=preload("res://shaders/armor_finish.gdshader") or source.material_overlay:
					return tag+" wrong finish"
				if mat.get_shader_parameter("tier")!=tier or mat.get_shader_parameter("family")!=Armor.FAMILY[family]:
					return tag+" stale finish"
				if tier==6 and mat.get_shader_parameter("accent")!=Armor.STONE[family]: return tag+" wrong hue"
			var glints := piece.get_node_or_null("Aureole") as MultiMeshInstance3D
			var sparks := piece.get_node_or_null("Stardust") as CPUParticles3D
			var bright := slot=="helmet" or piece.name==&"Shoulder"
			if (glints!=null)!=(bright and tier>=4) or (sparks!=null)!=(bright and tier>=5):
				return tag+" wrong effects"
			if glints:
				if not glints.layers or not glints.is_visible_in_tree() or glints.multimesh.mesh!=source.mesh.get_meta("glint"):
					return tag+" wrong glints"
			if sparks and (not sparks.emitting or not sparks.layers or not sparks.local_coords or sparks.emission_points!=source.mesh.get_meta("light_points")):
				return tag+" detached sparks"
		for j in SLOTS.size():
			if current[i][j][1]>=3 and not seen.has(["helmet/Head","chest/LeftArm","legs/Hips","boots/LeftLeg"][j]):
				return str(i)+" missing "+SLOTS[j]
	return ""
