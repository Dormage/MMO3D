extends RefCounted

# World X, Z and facing in degrees. Second City's pairs flank the four
# landings from city_gates.gd. Keep the centre of each approach open.
const POSTS := {
	"town": [
		Vector3(-.65,20,0), Vector3(2,20,0),
		Vector3(-2,-8,180), Vector3(2,-8,180),
		Vector3(-10,7.5,-90), Vector3(-10,10,-90),
		Vector3(13,6,90), Vector3(13,10,90)],
	"ruins2": [
		Vector3(3,19,0), Vector3(5,19,0),
		Vector3(3,-71,180), Vector3(5,-71,180),
		Vector3(-58,-27.3,-90), Vector3(-58,-25.3,-90),
		Vector3(73,-21,90), Vector3(73,-19,90)]
}

static func deploy(region: Node3D) -> void:
	var city: String = region.region_id
	if not POSTS.has(city) or region.has_node("CityWatch"):
		return
	var watch := Node3D.new()
	watch.name = "CityWatch"
	region.add_child(watch)
	var uniform := "crown_watch" if city == "town" else "ash_watch"
	var first := preload("res://scripts/townsfolk.gd").create(uniform)
	for post: Vector3 in POSTS[city]:
		var guard := first if watch.get_child_count() == 0 else first.duplicate()
		var index := watch.get_child_count()
		guard.name = uniform + str(index+1)
		watch.add_child(guard)
		guard.add_to_group("city_guards")
		# Cast below the gate roofs so we hit the walkable landing.
		var ray := PhysicsRayQueryParameters3D.create(Vector3(post.x,4,post.y),Vector3(post.x,-2,post.y),region.layer_ground)
		var hit := region.get_world_3d().direct_space_state.intersect_ray(ray)
		if hit.is_empty():
			push_error("Missing guard post at %s" % post)
			guard.queue_free()
			continue
		guard.global_position = hit.position
		guard.rotation_degrees.y = post.z + (9 if index%2==0 else -9)
		var player: AnimationPlayer = guard.find_child("AnimationPlayer",true,false)
		player.play("Idle")
		player.seek(fmod(index*1.53,player.current_animation_length),true)
		for mesh in guard.find_children("*","MeshInstance3D",true,false):
			mesh.visibility_range_end = 48
