extends "res://scripts/movement_client.gd"
## Ordered queues around the real WebSocket. Delay delivery without sleeping the engine.
var one_way := 0
var jitter := 0
var rng := RandomNumberGenerator.new()
var incoming := []
var outgoing := []
var stall_until := 0
var stalled := false
var movement := {}
var max_jump := 0.0

func configure(delay: int, variation: int, seed_value: int) -> void:
	one_way = delay
	jitter = variation
	rng.seed = seed_value

func _enqueue(queue: Array, bytes: PackedByteArray, hold := 0) -> bool:
	var due := Time.get_ticks_msec()+one_way+rng.randi_range(-jitter,jitter)
	queue.append([maxi(hold,due), bytes])
	return true

func _transmit(packet: PackedByteArray) -> bool:
	return _enqueue(outgoing,packet)

func _receive(bytes: PackedByteArray) -> bool:
	return _enqueue(incoming,bytes,stall_until)

func _physics_process(delta: float) -> void:
	var previous := clock
	var now := Time.get_ticks_msec()
	while not outgoing.is_empty() and outgoing.front()[0]<=now:
		if not super._transmit(outgoing.pop_front()[1]):
			_fail("Delayed send failed")
			return
	while not incoming.is_empty() and incoming.front()[0]<=now:
		if not super._receive(incoming.pop_front()[1]):
			_fail("Delayed receive failed")
			return
		if not frames.is_empty() and not movement.has(frames.back().tick):
			movement[frames.back().tick]=frames.back().points
	super(delta)
	if previous>=0:
		max_jump=maxf(max_jump,clock-previous)
