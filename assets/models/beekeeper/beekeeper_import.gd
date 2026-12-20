@tool
extends EditorScenePostImport
## Enable vertex colors as the albedo for the beekeeper, hives, bees and beeyard.
## Apply this as the Import Script on each assets/models/beekeeper/*.glb in the Import dock.
func _post_import(scene:Node) -> Object:
	for part:MeshInstance3D in scene.find_children("*","MeshInstance3D",true,false):
		for index in part.mesh.get_surface_count():
			var material := part.mesh.surface_get_material(index) as StandardMaterial3D
			if material:
				material.vertex_color_use_as_albedo = true
	return scene
