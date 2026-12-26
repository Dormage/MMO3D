extends SceneTree
## Validate the actual HUD decoder and world-to-chart offsets, including outer crossings.
func _initialize() -> void:
	var hud = load("res://scripts/minimap.gd").new()
	var checks := {"cave2":[Vector2(0,-115),Vector2(-115,0),Vector2.ZERO], "pines":[], "sobioor":[]}
	for span in preload("res://scripts/island_crossings.gd").SPANS:
		var mid: Vector3 = span[0]+span[1]*span[2]*.5
		checks.pines.append(Vector2(mid.x,mid.z))
	for z in [-76,0,76]:
		checks.sobioor.append(Vector2(-87+7*sin(z*.069)+3*sin(z*.149),z))
	for id in ["town","desert","ruins2","graveyard","island","wetlands","arena","dragon_lair","cave2","pines","sobioor"]:
		hud._load_chart(id)
		if not hud.terrain:
			push_error("Missing chart "+id)
			quit(1)
			return
		var image: Image = hud.terrain.get_image()
		var extent: Vector2 = Vector2(image.get_size())*hud.chart_step
		if id in ["town","desert","ruins2","graveyard","pines","sobioor"] and (minf(extent.x,extent.y)<245 or maxf(extent.x,extent.y)>255):
			push_error("Stale bounds "+id)
			quit(1)
			return
		for point in checks.get(id,[]):
			var cell := Vector2i((point-hud.chart_origin)/hud.chart_step)
			if not Rect2i(Vector2i.ZERO,image.get_size()).has_point(cell) or image.get_pixelv(cell).r8==20:
				push_error("Missing crossing "+id+" "+str(point))
				quit(1)
				return
		print(id," ",extent)
	hud.free()
	quit()
