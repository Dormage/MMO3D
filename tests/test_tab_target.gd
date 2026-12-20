extends SceneTree

class Hero extends CharacterBody3D:
	var network: Node
	var defeated := false

class Network extends Node:
	var self_id := 1
	var retry_until := 0
	var arena = null
	var peers := {}
	var inspected := 0
	func inspect_target(id: int):
		inspected = id

class Mob extends PopulationActor:
	func _ready():
		set_physics_process(false)

func _initialize():
	call_deferred("run")

func run():
	var player := Hero.new()
	root.add_child(player)
	var net := Network.new()
	player.add_child(net)
	player.network = net
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.position.y = 10
	camera.rotation.x = -PI/2
	camera.set_orthogonal(18, .1, 100)
	camera.current = true
	await process_frame
	# Install after ready to isolate selection from world setup.
	var battle = Node3D.new()
	root.add_child(battle)
	battle.set_script(load("res://scripts/island_combat.gd"))
	battle.gathering.free()
	battle.player = player
	battle.camera = camera
	for id in [2,3]:
		var peer := Hero.new()
		root.add_child(peer)
		peer.position.x = id * .2
		peer.set_meta("peer_id",id)
		peer.set_meta("inspect_hp",500)
		net.peers[id] = peer
	var mobs := []
	for x in [1,2,3,24]:
		var mob := Mob.new()
		root.add_child(mob)
		mob.position.x = x
		mob.add_to_group("island_enemies")
		mob.set_meta("server_id",x)
		mobs.append(mob)
	check_cycle(battle, net, [1,2,3,1])
	mobs[0].position.x = 4
	check_cycle(battle, net, [2,3])
	mobs[0].hide()
	mobs[1].health = 0
	mobs[2].health = 0
	check_cycle(battle, net, [-2,-3,-2])
	net.peers[3].set_meta("hostile",true)
	mobs[1].health = 60
	check_cycle(battle, net, [-3,2,-3])
	if failures == 0: print("PASS Tab targeting")
	quit(failures)

var failures := 0

func check_cycle(battle, net, ids: Array):
	for expected in ids:
		net.inspected = 0
		battle.cycle_target()
		if net.inspected != expected or battle.target != null:
			printerr("Expected ",expected," got ",net.inspected)
			failures += 1
