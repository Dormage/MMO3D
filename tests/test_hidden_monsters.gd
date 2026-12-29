extends SceneTree
## Monster name colours, the boss tier badge and the red outline behind cover.
## Needs a window for the picture part (-- --picture DIR); logic runs headless.
const Wire := preload("res://scripts/wire.gd")
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		failures += 1

func overlays(actor: Node, mat: Material) -> int:
	var count := 0
	for part: MeshInstance3D in actor._model.find_children("*","MeshInstance3D",true,false):
		if part.material_overlay == mat or (part.material_overlay and part.material_overlay.next_pass == mat): count += 1
	return count

func wall(stage: Node, at: Vector3, extent: Vector3, colour: Color) -> void:
	var box := MeshInstance3D.new()
	box.mesh = BoxMesh.new()
	box.mesh.size = extent
	var mat := StandardMaterial3D.new()
	mat.albedo_color = colour
	box.material_override = mat
	stage.add_child(box)
	box.position = at

func run() -> void:
	var payload := StreamPeerBuffer.new()
	payload.big_endian = true
	payload.put_u16(1)
	payload.put_u16(6)
	payload.put_data("kharoz".to_utf8_buffer())
	payload.put_u8(3)
	payload.put_u8(1)
	check(Wire.monster_tiers(payload.data_array)=={"kharoz":[3,true]},"Tier list is not read")
	check(Wire.monster_tiers(payload.data_array.slice(0,8))==null,"A cut tier list is accepted")
	var stage = load("res://tests/combat_feel.tscn").instantiate()
	root.add_child(stage)
	for i in 10: await process_frame
	var hud = stage.combat.hud
	stage.clear()
	stage.zoom = 17.
	# In memory only: every name on screen for the picture.
	var plates = root.get_node("Nameplates")
	plates.settings[plates.Category.MOB].name = plates.Visibility.ALWAYS
	plates.settings[plates.Category.TARGET].name = plates.Visibility.ALWAYS
	for i in 4: await process_frame
	var kinds := ["wolf","road_breaker","golem1","cloudhart","kharoz"]
	var tiers := [1,2,3,4,5]
	for i in 5: stage.net.monster_tiers[kinds[i]] = [tiers[i],i==4]
	var ids := []
	for i in 5: ids.append(stage.spawn(kinds[i],Vector3(i*2.6-5.6,0,-2. if i<4 else -3.5)))
	var actors: Array = ids.map(func(id): return stage.net.monsters.actors[id])
	stage.player.position = Vector3(-3.,0,-1.)
	stage.heroes[1].target = ids[4]
	# Cover in front of three of them; the second and the hero stand in the open.
	wall(stage,Vector3(-5.6,1.2,-.6),Vector3(1.1,2.4,.3),Color("7a6248"))
	wall(stage,Vector3(.1,1.5,.1),Vector3(2.,3.,.3),Color("6d7178"))
	wall(stage,Vector3(5.,3.,.6),Vector3(2.6,6.,.4),Color("7a6248"))
	for i in 60: await physics_frame
	hud.get_node("HiddenMonsters").refresh()
	check(hud.weapon_tier(stage.player)==3,"Stage hero is not tier 3")
	for i in 5:
		check(hud.monster_color(actors[i],Color.WHITE)==hud.TIER_GAP[i-2],"Wrong colour for "+kinds[i])
	# As written on the task: one tier lower is grey, two lower is green.
	check(hud.TIER_GAP[-1].s<.2 and hud.TIER_GAP[-2].g>hud.TIER_GAP[-2].r+.2,"Grey and green are swapped")
	stage.net.monster_tiers.erase("wolf")
	check(hud.monster_color(actors[0],Color.WHITE)==Color.WHITE,"An unknown tier is coloured")
	stage.net.monster_tiers.wolf = [1,false]
	var Hidden = hud.get_node("HiddenMonsters").get_script()
	for actor in actors: check(overlays(actor,Hidden.glow(actor))>0,"No outline on "+actor.species)
	check(overlays(stage.player,Hidden.mark())>0,"The hero is not marked")
	var args := OS.get_cmdline_user_args()
	if args.has("--picture"):
		for i in 4: await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(args[args.find("--picture")+1]+"/hidden.png")
	# A hit flash takes the overlay slot and gives it back.
	stage.combat.feel.flash(actors[1],"crit")
	hud.get_node("HiddenMonsters").refresh()
	check(overlays(actors[1],Hidden.glow(actors[1]))>0,"A flash drops the outline")
	for i in 40: await process_frame
	check(overlays(actors[1],Hidden.glow(actors[1]))>0,"The outline is lost after a flash")
	actors[2].position.x = 40.
	actors[2].global_position.x = 40.
	hud.get_node("HiddenMonsters").refresh()
	check(overlays(actors[2],Hidden.glow(actors[2]))==0,"A far monster keeps its outline")
	stage.clear()
	for i in 4: await process_frame
	hud.get_node("HiddenMonsters").refresh()
	check(overlays(stage.player,Hidden.mark())==0,"The hero stays marked without monsters")
	print("HIDDEN_MONSTERS_","PASS" if failures==0 else "FAIL")
	quit(mini(failures,1))
