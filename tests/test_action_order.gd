extends SceneTree
# Exercise the real input path and packet order without a live socket.
class Recorder extends "res://scripts/movement_client.gd":
	var requests := []
	func _send(kind: int, body := PackedByteArray()) -> bool:
		sequence += 1
		requests.append([kind,body])
		return true

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var hero = load("res://player.tscn").instantiate()
	hero.preview_only = true
	root.add_child(hero)
	var net := Recorder.new()
	net.self_id = 1
	net.player = hero
	hero.network = net
	hero.face_point(hero.global_position + Vector3.LEFT)
	net.steer(Vector3.LEFT)
	net.steer(Vector3.RIGHT)
	net.combat_intent(6)
	var ok: bool = net.requests.size()==3 and net.requests[1][0]==net.MOVE and net.requests[2][0]==0x0405
	var wire := StreamPeerBuffer.new()
	wire.big_endian = true
	wire.data_array = net.requests.back()[1]
	ok = ok and wire.get_u8()==6 and wire.get_16()==1000 and wire.get_16()==0
	net.move_to(hero.global_position+Vector3.BACK*4)
	hero.play_attack("rend",.3)
	net.steer(Vector3.ZERO)
	ok = ok and net.requests.size()==4 and net.requests.back()[0]==net.MOVE
	hero.network = null
	hero.free()
	net.hud.free()
	net.status.free()
	net.free()
	print("Action input order passed: ",ok)
	quit(0 if ok else 1)
