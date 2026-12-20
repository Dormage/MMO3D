extends RefCounted

# World X, Z and facing in degrees. Second City's pairs flank the four
# landings from city_gates.gd. Keep the centre of each approach open.
const POSTS := {
	"town": [
		Vector3(-45.75,-2.25,60), Vector3(-46.25,2.75,120),
		Vector3(46.75,-2.75,-60), Vector3(46.75,2.75,-120),
		Vector3(-31.75,-2.75,20), Vector3(26.75,-2.25,-65),
		Vector3(-16.75,-8.25,150), Vector3(-8.25,-8.25,-150)],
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
		guard.rotation_degrees.y = post.z if city == "town" else post.z + (9 if index%2==0 else -9)
		var player: AnimationPlayer = guard.find_child("AnimationPlayer",true,false)
		player.play("Idle")
		player.seek(fmod(index*1.53,player.current_animation_length),true)
		for mesh in guard.find_children("*","MeshInstance3D",true,false):
			mesh.visibility_range_end = 48
